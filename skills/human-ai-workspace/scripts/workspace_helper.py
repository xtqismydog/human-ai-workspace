#!/usr/bin/env python3
"""Read-only workspace audit and explicit, non-destructive review publishing.

Python 3.9+, standard library only. A recorded verification status is supplied by
the caller; this helper checks file consistency, never business correctness.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import quote
import uuid

SCHEMA = "human-ai-workspace-review/v1"
MARKER = "<!-- human-ai-workspace-review "
ENTRY = "review/current/ACCEPTANCE_NOTE.md"
LOCK = "review/.workspace-review.lock"
HISTORY = "work/review-history"
OLD_HISTORY = "review/history"
SNAPSHOT_LIMIT = 1024 * 1024


class WorkspaceError(ValueError):
    pass


def _root(value):
    root = Path(value).resolve()
    if not root.is_dir():
        raise WorkspaceError("Project root must be an existing directory")
    return root


def _safe(root, value, file=False):
    if not isinstance(value, str) or not value or "\x00" in value:
        raise WorkspaceError("Paths must be nonempty relative strings")
    clean = value.replace("\\", "/")
    if clean.startswith("/") or re.match(r"^[A-Za-z]:", clean) or ".." in clean.split("/"):
        raise WorkspaceError("Path escapes project scope: " + value)
    target = (root / clean).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        raise WorkspaceError("Resolved path escapes project scope: " + value)
    if file and not target.is_file():
        raise WorkspaceError("Required file is missing: " + value)
    return target


def _rel(root, path):
    return path.relative_to(root).as_posix()


def _sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stat(path):
    stat = path.stat()
    return {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def _identity(path, hash_files):
    before = _stat(path)
    result = dict(before)
    if hash_files:
        result["sha256"] = _sha(path)
    if before != _stat(path):
        raise WorkspaceError("File changed while being inspected: " + str(path))
    return result


def _json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _decode_entry(root, raw):
    first = raw.decode("utf-8-sig").splitlines()[0] if raw else ""
    if not first.startswith(MARKER):
        return None
    try:
        if not first.endswith(" -->"):
            raise ValueError("unterminated metadata")
        meta = json.loads(first[len(MARKER):-4])
        if not isinstance(meta, dict):
            raise ValueError("entry metadata must be an object")
        if meta["schema"] != SCHEMA:
            raise ValueError("unknown schema")
        manifest_path = _safe(root, meta["manifest"], file=True)
        if _sha(manifest_path) != meta["manifest_sha256"]:
            raise ValueError("manifest digest mismatch")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("manifest must be an object")
        if manifest["schema"] != SCHEMA or manifest["task_id"] != meta["task_id"]:
            raise ValueError("manifest/task identity mismatch")
        if Path(manifest["project_root"]).resolve() != root:
            raise ValueError("manifest belongs to a different project")
    except (KeyError, ValueError, TypeError, AttributeError, OSError, UnicodeError) as exc:
        raise WorkspaceError("Managed entry is invalid: " + str(exc))
    return meta, manifest


def _current(root):
    entry = _safe(root, ENTRY)
    if not entry.exists():
        return None, None
    if not entry.is_file():
        raise WorkspaceError("Current entry is not a file")
    raw = entry.read_bytes()
    decoded = _decode_entry(root, raw)
    return raw, decoded


def _validate_plan(root, plan):
    if not isinstance(plan, dict):
        raise WorkspaceError("Plan must be a JSON object")
    task = plan.get("task_id", "")
    if not isinstance(task, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", task):
        raise WorkspaceError("task_id must use 1-64 ASCII letters, digits, '-' or '_'")
    for field in ("summary", "next_action"):
        if not isinstance(plan.get(field), str) or not plan[field].strip():
            raise WorkspaceError(field + " must be a nonempty string")
    verification = plan.get("verification", {})
    if not isinstance(verification, dict):
        raise WorkspaceError("verification must be an object")
    status = verification.get("status")
    if status == "failed":
        raise WorkspaceError("Verification failed; current review will not be replaced")
    if status not in ("passed", "partial", "unverified"):
        raise WorkspaceError("Unknown verification status")
    evidence = verification.get("evidence", [])
    if not isinstance(evidence, list) or (status in ("passed", "partial") and not evidence):
        raise WorkspaceError("passed/partial requires existing evidence files")
    _session(plan)
    if "limit" in verification and (not isinstance(verification["limit"], str) or not verification["limit"].strip()):
        raise WorkspaceError("verification.limit must be nonempty text")
    reserved = {_safe(root, ENTRY), _safe(root, LOCK)}
    for source in evidence:
        if _safe(root, source, file=True) in reserved:
            raise WorkspaceError("Entry/lock cannot be used as artifact source or evidence")
    if verification.get("retention") not in (None, "snapshot", "reference"):
        raise WorkspaceError("retention must be snapshot or reference")
    artifacts = plan.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise WorkspaceError("At least one explicit artifact is required")
    identifiers = set()
    for item in artifacts:
        if not isinstance(item, dict):
            raise WorkspaceError("Each artifact must be an object")
        if _safe(root, item.get("source"), file=True) in reserved:
            raise WorkspaceError("Entry/lock cannot be used as artifact source or evidence")
        if item.get("delivery", "link") not in ("link", "copy"):
            raise WorkspaceError("delivery must be link or copy")
        if not isinstance(item.get("label"), str) or not item["label"].strip():
            raise WorkspaceError("Artifact label must be a nonempty string")
        if item.get("retention") not in (None, "snapshot", "reference"):
            raise WorkspaceError("retention must be snapshot or reference")
        identifier = _artifact_key(root, item)
        if identifier in identifiers:
            raise WorkspaceError("Duplicate artifact identity in plan: " + identifier)
        identifiers.add(identifier)
    old, managed = _current(root)
    for target in ("review", "review/current", _history_dir(managed), ENTRY, LOCK):
        _safe(root, target)
    if old is not None and managed is None:
        raise WorkspaceError("Existing entry is unmanaged; refusing to take it over")
    if managed and managed[0]["task_id"] != task:
        raise WorkspaceError("Task scope conflict; another task owns the current entry")
    return old


def _md(value):
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", " ").replace("\r", " ").replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def _artifact_key(root, item):
    if "artifact_id" in item:
        value = item["artifact_id"]
        if not isinstance(value, str) or not value.strip() or len(value) > 128 or any(ord(c) < 32 for c in value):
            raise WorkspaceError("artifact_id must be a nonempty string up to 128 characters")
        return "id:" + value
    source = _rel(root, _safe(root, item.get("source")))
    return "source:" + os.path.normcase(source).replace("\\", "/")


def _link(root, relative, page=ENTRY):
    destination = _safe(root, relative)
    link = os.path.relpath(destination, _safe(root, page).parent).replace("\\", "/")
    return quote(link, safe="/._-~")


def _visible_link(root, label, target, page, en=False):
    if _safe(root, target).is_file():
        return "[" + _md(label) + "](" + _link(root, target, page) + ")"
    return _md(label) + " — `" + target.replace("`", "") + ("` (missing)" if en else "`（文件未找到，仅保留登记）")


def _round_ref(root, meta, manifest):
    page = _safe(root, meta["manifest"]).parent / "REVIEW.md"
    return {"manifest": meta["manifest"], "manifest_sha256": meta["manifest_sha256"],
            "page": _rel(root, page) if page.is_file() else None,
            "summary": manifest["summary"], "created_at_utc": manifest.get("created_at_utc", ""),
            "session": manifest.get("session", {})}


def _load_ref(root, reference):
    raw = (MARKER + json.dumps({"schema": SCHEMA, "task_id": reference["task_id"],
                                "manifest": reference["manifest"],
                                "manifest_sha256": reference["manifest_sha256"]}) + " -->").encode("utf-8")
    return _decode_entry(root, raw)


def _history_refs(root, managed, searchable=False):
    """Follow only the committed current chain, never arbitrary staging folders."""
    if not managed:
        return []
    result, seen = [], set()
    pending = [managed]
    queued = {managed[0]["manifest"]: managed[0]["manifest_sha256"]}
    while pending:
        meta, manifest = pending.pop(0)
        if meta["manifest"] in seen:
            continue
        seen.add(meta["manifest"])
        if len(seen) > 1000:
            raise WorkspaceError("Review history exceeds the supported 1000 committed rounds")
        ref = _round_ref(root, meta, manifest)
        ref["task_id"] = manifest["task_id"]
        if searchable:
            s = ref["session"]
            ref["limit"] = manifest["verification"].get("limit", "")
            ref["_search"] = [ref["summary"], ref["created_at_utc"], ref["limit"]]
            ref["_search"].extend(s.get(k, "") for k in ("why", "how", "started_at", "ended_at"))
            for item in manifest["artifacts"]:
                if item.get("origin_manifest", meta["manifest"]) == meta["manifest"]:
                    ref["_search"].extend([item["label"], item["source"]])
        result.append(ref)
        history = manifest.get("history", [])
        if not isinstance(history, list):
            raise WorkspaceError("Manifest history must be a list")
        for previous in history:
            if not isinstance(previous, dict):
                raise WorkspaceError("History reference must be an object")
            key = previous["manifest"]
            if key in queued:
                if queued[key] != previous["manifest_sha256"]:
                    raise WorkspaceError("Conflicting references to a committed manifest")
                continue
            queued[key] = previous["manifest_sha256"]
            pending.append(_load_ref(root, previous))
        # v2 stored no parent reference, but its rollback entry carries a digest-checked
        # pointer to the prior committed manifest. Its broken body is not used.
        if not history:
            folder = _safe(root, meta["manifest"]).parent
            for name in ("previous_entry.raw.txt", "previous_entry.md"):
                rollback = folder / name
                if rollback.is_file():
                    previous = _decode_entry(root, rollback.read_bytes())
                    if previous:
                        pending.append(previous)
                    break
    return result


def _utc(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)", value):
        raise WorkspaceError("Work times require ISO 8601 dates with a timezone")
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(dt.timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise WorkspaceError("Invalid work time") from exc


def _session(plan):
    if plan.get("language", "zh") not in ("en", "zh"):
        raise WorkspaceError("language must be en or zh")
    if "session" not in plan:
        return {}
    value = plan["session"]
    if not isinstance(value, dict):
        raise WorkspaceError("session must be an object")
    session = {}
    for field in ("id", "why", "how"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            raise WorkspaceError("session." + field + " must be a nonempty string")
        session[field] = value[field].strip()
    if "started_at" in value or "ended_at" in value:
        start, end = (_utc(value.get(k)) for k in ("started_at", "ended_at"))
        if end < start:
            raise WorkspaceError("The work period ends before it starts")
        session.update(started_at=start.isoformat().replace("+00:00", "Z"),
                       ended_at=end.isoformat().replace("+00:00", "Z"))
    return session


def _periods(refs):
    """Group only adjacent deliveries with a deliberately shared session ID."""
    groups = []
    for ref in refs:
        sid = ref.get("session", {}).get("id")
        if not sid or not groups or groups[-1]["id"] != sid:
            groups.append({"id": sid, "summary": ref["summary"], "rounds": []})
        groups[-1]["rounds"].append(ref)
    return groups


def _when(refs, en):
    sessions = [ref.get("session", {}) for ref in refs]
    if all(s.get("started_at") and s.get("ended_at") for s in sessions):
        start = min(_utc(s["started_at"]) for s in sessions)
        end = max(_utc(s["ended_at"]) for s in sessions)
        fmt = "%H:%M" if start.date() == end.date() else "%Y-%m-%d %H:%M"
        return start.strftime("%Y-%m-%d %H:%M") + "–" + end.strftime(fmt) + " UTC"
    stamp = refs[0].get("created_at_utc", "")
    if not stamp:
        return "Undated" if en else "时间未记录"
    try:
        stamp = _utc(stamp).strftime("%Y-%m-%d %H:%M UTC")
    except WorkspaceError:
        stamp = _md(stamp)
    return ("Delivered " if en else "交付于 ") + stamp


def _target(root, item, origin, historical=False):
    if historical:
        return item.get("history_path", item["published"]), False
    if item.get("retention") == "snapshot" and item.get("origin_manifest") != origin:
        source = _safe(root, item["source"])
        if not source.is_file() or _stat(source) != {k: item[k] for k in ("size", "mtime_ns")}:
            return item["history_path"], True
    return item["published"], False


def _timeline(root, refs, page, en):
    recent, earlier = [], []
    for index, period in enumerate(_periods(refs)):
        rounds = period["rounds"]
        first = rounds[0]
        title = _when(rounds, en) + " · " + first["summary"]
        link = _visible_link(root, title, first["page"] or first["manifest"], page, en)
        if index < 3:
            recent.append("- " + link)
        else:
            earlier.append("- " + link)
        for ref in rounds[1:]:
            label = _when([ref], en) + " · " + ref["summary"]
            earlier.append("- " + _visible_link(root, label, ref["page"] or ref["manifest"], page, en))
    if earlier:
        caption = "Earlier sessions and intermediate deliveries" if en else "更早的工作和同一时段的其他交付"
        recent.extend(["", "<details><summary>" + caption + "</summary>", "", *earlier, "", "</details>"])
    return recent


def _note(root, manifest, manifest_relative, manifest_digest, page=ENTRY, historical=False,
          history=None):
    meta = {"schema": SCHEMA, "task_id": manifest["task_id"], "manifest": manifest_relative,
            "manifest_sha256": manifest_digest}
    en = manifest.get("language") == "en"
    def tr(zh, english):
        return english if en else zh

    def link(label, target):
        return _visible_link(root, label, target, page, en)

    session = manifest.get("session", {})
    check = manifest["verification"]
    status = {"passed": tr("已完成登记的检查", "Recorded checks passed"),
              "partial": tr("仅完成部分检查", "Partly checked"),
              "unverified": tr("尚未核验", "Unverified")}[check["status"]]
    lines = [MARKER + json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + " -->",
             "# " + _md(manifest["summary"]), ""]
    if historical:
        lines.extend(["> " + _when([manifest], en) + tr(" · 当时的记录", " · As delivered"), ""])
    if session:
        lines.extend([_md(session["why"]), "", _md(session["how"]), ""])
    lines.extend(["**" + tr("当时的下一步" if historical else "接下来",
                          "Next at the time" if historical else "Next") + "**　" +
                  _md(manifest["next_action"]), "", "**" + status + "**" +
                  (" · " + _md(check["limit"]) if check.get("limit") else ""), ""])
    if historical:
        lines.extend([tr("## 当时可用的文件", "## Files at the time"), ""])
    else:
        lines.extend([tr("## 现在用这些", "## Use these files"), ""])
    details = []
    for item in manifest["artifacts"]:
        target, fallback = _target(root, item, manifest_relative, historical)
        origin = item.get("origin_manifest")
        inherited = origin and origin != manifest_relative
        badge = ""
        if fallback:
            badge = tr(" · 源文件已变化，尚未重新交付，打开上次快照",
                       " · Source changed, opening the last delivered snapshot")
        elif historical and item.get("retention") != "snapshot":
            badge = tr(" · 仅引用，未保存旧内容", " · Reference only, original bytes not saved")
        elif not historical and item["delivery"] == "copy":
            badge = tr(" · 核对过的副本", " · Verified copy")
        lines.append("- " + link(item["label"], target) + badge)
        fact = _md(item["label"])
        if inherited:
            origin_page = _rel(root, _safe(root, origin).parent / "REVIEW.md")
            fact += " · " + link(tr("沿用成果，见原检查", "Carried forward, see original checks"),
                                  origin_page if _safe(root, origin_page).is_file() else origin)
        if item.get("retention") == "snapshot":
            fact += " · " + link(tr("已保存快照", "Saved snapshot"), item["history_path"])
        else:
            fact += tr(" · 仅引用，未保存旧内容", " · Reference only, original bytes not saved")
        if item["delivery"] == "copy" and not historical:
            fact += " · " + link(tr("原文件", "Source"), item["source"])
        details.append("- " + fact)
    if not historical:
        refs = [_round_ref(root, meta, manifest)] + (history if history is not None else manifest["history"])
        lines.extend(["", tr("## 最近做了什么", "## Recent work"), ""])
        lines.extend(_timeline(root, refs, page, en))
    lines.extend(["", "<details><summary>" + tr("查看检查记录和文件来源", "Checks and file sources") +
                  "</summary>", "", *details, ""])
    for i, item in enumerate(check["evidence"], 1):
        target = item.get("history_path", item["source"]) if historical else item["source"]
        suffix = "" if item.get("retention") == "snapshot" else tr(" · 仅引用，未保存旧证据", " · Reference only")
        lines.append("- " + link(tr("本次检查 ", "Evidence ") + str(i), target) + suffix)
    lines += ["", link(tr("文件清单", "Manifest"), manifest_relative) + " · " +
              tr("检查范围以实际证据为准，尚需人工验收。", "Recorded checks do not establish human approval."),
              "", "</details>", ""]
    return "\n".join(lines).encode("utf-8")


def recall(root, query="", limit=5):
    """Search delivery metadata, with no transcript access or persistent database."""
    root = _root(root)
    if limit < 1:
        raise WorkspaceError("limit must be positive")
    result = {"status": "no_entry", "sessions": [], "current": [], "errors": [], "mutations": False}
    try:
        raw, managed = _current(root)
        if not managed:
            if raw is not None:
                result["status"] = "unmanaged_entry"
            return result
        meta, manifest = managed
        refs = _history_refs(root, managed, searchable=True)
        for item in manifest["artifacts"]:
            target, fallback = _target(root, item, meta["manifest"])
            result["current"].append({"label": item["label"], "target": target,
                                      "available": _safe(root, target).is_file(), "snapshot_fallback": fallback})
        needle = query.strip().casefold()
        for group in _periods(refs):
            if needle and not any(needle in field.casefold() for ref in group["rounds"]
                                  for field in ref["_search"]):
                continue
            for ref in group["rounds"]:
                del ref["_search"]
            result["sessions"].append(group)
            if len(result["sessions"]) >= limit:
                break
        result.update(status="ok", entry=ENTRY, next_action=manifest["next_action"])
    except (WorkspaceError, KeyError, ValueError, TypeError, AttributeError, OSError, UnicodeError) as exc:
        result.update(status="issues", errors=[str(exc)])
    return result


def _preserve(root, source, record, version, name, requested=None):
    retention = requested or ("snapshot" if source.stat().st_size <= SNAPSHOT_LIMIT else "reference")
    record["retention"] = retention
    if retention == "reference":
        record["history_path"] = record.get("published", record["source"])
        return
    if record.get("delivery") == "copy":
        record.update(history_path=record["published"], history_sha256=record["sha256"],
                      history_stat=record["published_stat"])
        return
    snapshot = version / "snapshots" / name
    snapshot.parent.mkdir(exist_ok=True)
    digest = record.get("sha256") or _sha(source)
    shutil.copyfile(str(source), str(snapshot))
    if _sha(snapshot) != digest or _stat(source) != {k: record[k] for k in ("size", "mtime_ns")}:
        raise WorkspaceError("Snapshot verification failed or source changed: " + record["source"])
    record.update(history_path=_rel(root, snapshot), history_sha256=digest,
                  history_stat=_stat(snapshot))
    record.setdefault("sha256", digest)


def _ensure_history_pages(root, refs):
    """Add a derived human view to known legacy rounds, never new snapshots."""
    for ref in refs:
        if ref.get("page"):
            continue
        meta, manifest = _load_ref(root, ref)
        page_path = _safe(root, ref["manifest"]).parent / "REVIEW.md"
        page = _rel(root, page_path)
        if not page_path.exists():
            with page_path.open("xb") as stream:
                stream.write(_note(root, manifest, ref["manifest"], ref["manifest_sha256"],
                                   page=page, historical=True))
        ref["page"] = page


def _history_dir(managed):
    if managed and managed[0]["manifest"].startswith(("review/history/", "review/versions/")):
        return OLD_HISTORY
    return HISTORY


def publish(root, plan, apply=False, hash_files=False):
    root = _root(root)
    original = _validate_plan(root, plan)
    if not apply:
        return {"status": "dry_run", "task_id": plan["task_id"], "entry": ENTRY,
                "artifacts": plan["artifacts"], "mutations": False}
    review = _safe(root, "review")
    review.mkdir(exist_ok=True)
    lock = _safe(root, LOCK)
    try:
        descriptor = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise WorkspaceError("Review lock exists; inspect its owner before retrying")
    version = None
    temporary = None
    committed = False
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"pid": os.getpid(), "task_id": plan["task_id"]}, stream)
        if _validate_plan(root, plan) != original:
            raise WorkspaceError("Current entry changed; refusing to overwrite another update")
        managed = _current(root)[1]
        history = _history_refs(root, managed)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:8]
        if len(history) >= 1000:
            raise WorkspaceError("Review limit reached (1000 rounds), preserve this project and start a new task")
        version = _safe(root, _history_dir(managed) + "/" + plan["task_id"] + "/" + stamp)
        version.mkdir(parents=True, exist_ok=False)
        if original is not None:
            (version / "previous_entry.raw.txt").write_bytes(original)
        relative = _rel(root, version / "manifest.json")
        manifest = {"schema": SCHEMA, "project_root": str(root), "task_id": plan["task_id"],
                    "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
                    "summary": plan["summary"], "next_action": plan["next_action"],
                    "verification": {"status": plan["verification"]["status"], "evidence": []},
                    "language": plan.get("language", managed[1].get("language", "zh") if managed else "zh"),
                    "session": _session(plan), "artifacts": [], "history": history[:1]}
        if "limit" in plan["verification"]:
            manifest["verification"]["limit"] = plan["verification"]["limit"]
        for index, source in enumerate(plan["verification"].get("evidence", []), 1):
            path = _safe(root, source, file=True)
            record = dict(source=_rel(root, path), **_identity(path, hash_files))
            _preserve(root, path, record, version, "evidence-%03d-" % index + path.name,
                      plan["verification"].get("retention"))
            manifest["verification"]["evidence"].append(record)
        for index, item in enumerate(plan["artifacts"], 1):
            source = _safe(root, item["source"], file=True)
            delivery = item.get("delivery", "link")
            identity = _identity(source, hash_files or delivery == "copy")
            record = dict(source=_rel(root, source), label=item["label"], delivery=delivery,
                          published=_rel(root, source), origin_manifest=relative, **identity)
            if "artifact_id" in item:
                record["artifact_id"] = item["artifact_id"]
            if delivery == "copy":
                destination = version / "artifacts" / str(index) / source.name
                destination.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(str(source), str(destination))
                if _sha(destination) != identity["sha256"] or _stat(source) != {k: identity[k] for k in ("size", "mtime_ns")}:
                    raise WorkspaceError("Copy verification failed or source changed: " + item["source"])
                record.update(published=_rel(root, destination), published_stat=_stat(destination))
            _preserve(root, source, record, version, "artifact-%03d-" % index + source.name,
                      "snapshot" if delivery == "copy" else item.get("retention"))
            manifest["artifacts"].append(record)
        # A later copy may take long enough for an earlier linked artifact or
        # evidence file to change. Recheck every recorded identity before switch.
        for record in manifest["verification"]["evidence"] + manifest["artifacts"]:
            source = _safe(root, record["source"], file=True)
            if _stat(source) != {k: record[k] for k in ("size", "mtime_ns")}:
                raise WorkspaceError("Source changed before publication: " + record["source"])
            if record.get("delivery") == "copy":
                copied = _safe(root, record["published"], file=True)
                if _stat(copied) != record["published_stat"]:
                    raise WorkspaceError("Review copy changed before publication: " + record["published"])
            if record.get("retention") == "snapshot":
                snapshot = _safe(root, record["history_path"], file=True)
                if _stat(snapshot) != record["history_stat"]:
                    raise WorkspaceError("History snapshot changed before publication: " + record["history_path"])
        # A publication only supersedes its own stable artifact identities.
        # Omitted independent results remain visible, with their original
        # evidence/manifest pointers. They are not re-certified by this round.
        retained = {}
        if managed:
            for prior in managed[1]["artifacts"]:
                record = dict(prior)
                record.setdefault("origin_manifest", managed[0]["manifest"])
                retained[_artifact_key(root, record)] = record
        for record in manifest["artifacts"]:
            retained[_artifact_key(root, record)] = record
        manifest["artifacts"] = list(retained.values())
        _ensure_history_pages(root, history)
        manifest_path = version / "manifest.json"
        manifest_path.write_bytes(_json_bytes(manifest))
        page = _rel(root, version / "REVIEW.md")
        (version / "REVIEW.md").write_bytes(_note(root, manifest, relative, _sha(manifest_path),
                                                 page=page, historical=True))
        note = _note(root, manifest, relative, _sha(manifest_path), history=history)
        current = _safe(root, ENTRY)
        current.parent.mkdir(exist_ok=True)
        current_bytes = current.read_bytes() if current.exists() else None
        if current_bytes != original:
            raise WorkspaceError("Current entry changed before switch; old entry remains")
        # Only this one entry replacement is atomic. Versions and files are not
        # a filesystem-wide transaction; failed versions remain for inspection.
        temporary = current.parent / (".ACCEPTANCE_NOTE." + uuid.uuid4().hex + ".tmp")
        with temporary.open("xb") as stream:
            stream.write(note)
            stream.flush()
            os.fsync(stream.fileno())
        # An editor that does not cooperate with our lock can change the entry
        # while the temporary file is being written. Refuse that lost update.
        latest_bytes = current.read_bytes() if current.exists() else None
        if latest_bytes != original:
            raise WorkspaceError("Current entry changed before final switch; external update remains")
        os.replace(str(temporary), str(current))
        committed = True
        temporary = None
        return {"status": "published", "task_id": plan["task_id"], "entry": ENTRY,
                "manifest": relative, "verification_status_recorded": manifest["verification"]["status"],
                "business_correctness": "not assessed by this helper"}
    except Exception as exc:
        detail = ""
        if version is not None:
            if not committed:
                # Only the exclusively created candidate directory is moved.
                # Both resolved endpoints are checked inside this project.
                try:
                    failed = _safe(root, "review/.failed/" + plan["task_id"] + "/" + version.name)
                    source = _safe(root, _rel(root, version))
                    failed.parent.mkdir(parents=True, exist_ok=True)
                    if source.exists():
                        os.rename(str(source), str(failed))
                    version = failed
                except (OSError, WorkspaceError) as isolation_error:
                    detail += "; FAILED publication; failed-version isolation also failed: " + str(isolation_error)
                    try:
                        marker = _safe(root, _rel(root, version) + "/FAILED_PUBLICATION.txt")
                        marker.write_text("FAILED: current entry was not committed.\n" + str(exc) + "\n", encoding="utf-8")
                    except (OSError, WorkspaceError) as marker_error:
                        detail += "; could not write FAILED marker: " + str(marker_error)
            detail += "; inspect retained version: " + _rel(root, version)
        if temporary is not None and temporary.exists():
            detail += "; retained temporary entry: " + _rel(root, temporary)
        raise WorkspaceError(str(exc) + detail)
    finally:
        # This process created the lock. A pre-existing lock is never removed.
        lock.unlink()


def _audit_target(root, target, role, expected_stat, digest, hash_files, result):
    changed = _stat(target) != expected_stat
    matches = _sha(target) == digest if hash_files and digest else None
    if matches is False:
        result["errors"].append(role + " content digest mismatch: " + _rel(root, target))
    if changed:
        message = role + " metadata changed: " + _rel(root, target)
        if matches is True:
            result["warnings"].append(message + "; recorded content digest still matches")
        else:
            suffix = "; run audit --hash to check recorded content" if digest and not hash_files else ""
            result["errors"].append(message + suffix)


def _audit_record(root, record, hash_files, result, prefer_snapshot=False):
    source = _safe(root, record["source"])
    expected = {k: record[k] for k in ("size", "mtime_ns")}
    if prefer_snapshot and record.get("retention") == "snapshot":
        snapshot = _safe(root, record["history_path"], file=True)
        _audit_target(root, snapshot, "Delivered snapshot", record["history_stat"],
                      record["history_sha256"], hash_files, result)
        if not source.is_file():
            result["warnings"].append("Original source is missing; delivered snapshot remains: " + record["source"])
        elif _stat(source) != expected or (hash_files and record.get("sha256") and _sha(source) != record["sha256"]):
            result["warnings"].append("Original source changed; delivered snapshot remains: " + record["source"])
        return
    source = _safe(root, record["source"], file=True)
    targets = [(source, "Source", expected)]
    if record.get("delivery") == "copy":
        copied = _safe(root, record["published"], file=True)
        targets.append((copied, "Review copy", record["published_stat"]))
    if record.get("retention") == "snapshot" and record["history_path"] not in (record["source"], record.get("published")):
        snapshot = _safe(root, record["history_path"], file=True)
        targets.append((snapshot, "History snapshot", record["history_stat"]))
    digest = record.get("sha256")
    if hash_files and not digest:
        result["warnings"].append("Digest not recorded; cannot verify content identity: " + record["source"])
    for target, role, expected_stat in targets:
        _audit_target(root, target, role, expected_stat, digest, hash_files, result)


def audit(root, hash_files=False):
    root = _root(root)
    result = {"status": "no_entry", "errors": [], "warnings": [], "unmanaged_current": [],
              "mutations": False, "business_correctness": "not assessed by this helper"}
    try:
        current = _safe(root, "review/current")
        if current.is_dir():
            result["unmanaged_current"] = [{"path": _rel(root, p), "action": "preserve"}
                                           for p in current.iterdir() if p.name != "ACCEPTANCE_NOTE.md"]
        raw, managed = _current(root)
        if raw is None:
            return result
        if managed is None:
            result["status"] = "unmanaged_entry"
            result["warnings"].append("Existing entry is not tool-managed; it was preserved")
            return result
        meta, manifest = managed
        result.update(status="ok", task_id=meta["task_id"], manifest=meta["manifest"],
                      verification_status_recorded=manifest["verification"]["status"])
        for record in manifest["verification"]["evidence"]:
            _audit_record(root, record, hash_files, result)
        origins = {r["manifest"]: r for r in _history_refs(root, managed)}
        checked_origins = set()
        for record in manifest["artifacts"]:
            origin = record.get("origin_manifest")
            retained = bool(origin and origin != meta["manifest"])
            source = _safe(root, record["source"])
            changed = not source.is_file() or _stat(source) != {k: record[k] for k in ("size", "mtime_ns")}
            _audit_record(root, record, hash_files, result, prefer_snapshot=retained and changed)
            if retained and origin not in checked_origins:
                if origin not in origins:
                    raise WorkspaceError("Retained result lacks a committed origin: " + origin)
                origin_manifest = _load_ref(root, origins[origin])[1]
                for evidence in origin_manifest["verification"]["evidence"]:
                    _audit_record(root, evidence, hash_files, result, prefer_snapshot=True)
                checked_origins.add(origin)
        result["hash_check"] = "requested" if hash_files else "not requested; stat checks only"
    except (WorkspaceError, KeyError, ValueError, TypeError, AttributeError, OSError, UnicodeError) as exc:
        result["errors"].append(str(exc))
    if result["errors"]:
        result["status"] = "issues"
    return result


def browse(root):
    """Read the committed catalogue, including legacy versions, without writes."""
    root = _root(root)
    result = {"status": "no_entry", "current": [], "history": [], "errors": [],
              "mutations": False, "business_correctness": "not assessed by this helper"}
    try:
        raw, managed = _current(root)
        if raw is None:
            return result
        if managed is None:
            result["status"] = "unmanaged_entry"
            return result
        result.update(status="ok", task_id=managed[0]["task_id"], current=managed[1]["artifacts"],
                      history=_history_refs(root, managed))
    except (WorkspaceError, KeyError, ValueError, TypeError, AttributeError, OSError, UnicodeError) as exc:
        result["status"] = "issues"
        result["errors"].append(str(exc))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("audit", "publish", "browse", "recall"):
        command = sub.add_parser(name)
        command.add_argument("--root", required=True)
        if name in ("audit", "publish"):
            command.add_argument("--hash", action="store_true", dest="hash_files")
        if name == "recall":
            command.add_argument("--query", default="")
            command.add_argument("--limit", type=int, default=5)
        if name == "publish":
            command.add_argument("--plan", required=True)
            command.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            result = audit(args.root, args.hash_files)
        elif args.command == "recall":
            result = recall(args.root, args.query, args.limit)
        elif args.command == "browse":
            result = browse(args.root)
        else:
            plan = json.loads(Path(args.plan).read_text(encoding="utf-8-sig"))
            result = publish(args.root, plan, args.apply, args.hash_files)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result.get("errors") else 0
    except (WorkspaceError, ValueError, OSError, UnicodeError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
