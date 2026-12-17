"""Guard an existing local file across a revision. Standard library, Python 3.9+."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile


class Blocked(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Blocked(reason)


def local(value):
    raw = Path(value)
    require(
        ".." not in raw.parts and not str(raw).startswith(("\\\\", "//")),
        "use a local path without ..",
    )
    p = raw.absolute()
    for part in (*reversed(p.parents), p):
        try:
            s = part.lstat()
        except FileNotFoundError:
            continue
        require(
            not stat.S_ISLNK(s.st_mode)
            and not getattr(s, "st_file_attributes", 0) & 1024,
            "link or reparse point: " + str(part),
        )
    return p


def digest(p):
    p = local(p)
    s = p.stat()
    require(
        stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size,
        "need a nonempty, independent regular file",
    )
    with p.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    t = p.stat()
    require(
        os.path.samestat(s, t)
        and (s.st_size, s.st_mtime_ns) == (t.st_size, t.st_mtime_ns),
        "file changed during read",
    )
    return h.hexdigest()


def siblings(target):
    return {
        p.name
        for p in target.parent.iterdir()
        if p.suffix.casefold() == target.suffix.casefold()
    }


def archive(source, work, sha):
    dst = local(work / "versions" / sha / source.name)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        with source.open("rb") as inp, dst.open("xb") as out:
            shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
    require(digest(dst) == sha, "snapshot mismatch")
    return dst


def prepare(target, work):
    target, work = local(target), local(work)
    require(
        work != target.parent and work not in target.parents,
        "choose a separate staging directory",
    )
    old = digest(target)
    work.mkdir(parents=True, exist_ok=True)
    require(
        work.stat().st_dev == target.stat().st_dev,
        "working folder must be on the same volume",
    )
    backup = archive(target, work, old)
    require(digest(target) == old, "source changed, start again")
    job = Path(tempfile.mkdtemp(prefix="edit-", dir=work))
    (job / "candidate").mkdir()
    state = dict(target=str(target), before=old, existing=sorted(siblings(target)))
    (job / "source.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf8"
    )
    return dict(
        job=str(job),
        backup=str(backup),
        candidate=str(job / "candidate" / target.name),
        before=old,
    )


def check(target, job, expected=None, apply=False, verify=False, separate=()):
    target, job = local(target), local(job)
    require(not (apply and verify), "choose one operation")
    meta = json.loads(local(job / "source.json").read_text("utf8"))
    require(str(target) == meta["target"], "original path changed")
    old = meta["before"]
    require(re.fullmatch("[0-9a-f]{64}", old), "invalid original digest")
    versions = job.parent / "versions"
    backup = versions / old / target.name
    require(digest(backup) == old, "prior backup unavailable")
    current = digest(target)

    def check_folder():
        extra = siblings(target) - set(meta["existing"]) - set(separate)
        require(not extra, "review new same-format files: " + ", ".join(sorted(extra)))

    check_folder()
    if verify:
        require(
            current == expected
            and digest(versions / current / target.name) == expected,
            "visible file differs from approved result",
        )
        return dict(
            status="verified", current=str(target), sha256=current, prior=str(backup)
        )
    require(current == old, "source changed after prepare, reconcile edits")
    candidate = local(job / "candidate" / target.name)
    new = digest(candidate)
    require(new != old, "no change")
    if not apply:
        return dict(
            status="preview", target=str(target), candidate=str(candidate), sha256=new
        )
    require(expected == new, "candidate differs from reviewed bytes")
    # Only this helper's own short-lived lock may be removed.
    lock = target.parent / (
        ".revision-"
        + hashlib.sha256(os.path.normcase(target.name).encode()).hexdigest()[:16]
        + ".lock"
    )
    with lock.open("x") as f:
        f.write(str(os.getpid()))
    try:
        archive(candidate, job.parent, new)
        check_folder()
        if target.suffix.lower() in (
            ".docx",
            ".doc",
            ".pptx",
            ".ppt",
            ".xlsx",
            ".xls",
            ".docm",
            ".xlsm",
            ".pptm",
        ):
            possible = ["~$" + target.name[i:] for i in range(3)] + [
                ".~lock." + target.name + "#"
            ]
            require(
                not any((target.parent / k).exists() for k in possible),
                "Office owner file found, keep candidate staged",
            )
        require(
            digest(candidate) == new
            and digest(backup) == old
            and digest(target) == old,
            "file changed before switch",
        )
        os.replace(candidate, target)
        require(digest(target) == new, "readback failed, check both retained versions")
        return dict(
            status="replaced", current=str(target), sha256=new, prior=str(backup)
        )
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("prepare", "preview", "apply", "verify"):
        p = sub.add_parser(action)
        p.add_argument("file", type=Path)
        if action == "prepare":
            p.add_argument("--work", type=Path, required=True)
        else:
            p.add_argument("--job", type=Path, required=True)
            p.add_argument(
                "--independent", action="append", default=[], metavar="BASENAME"
            )
            if action != "preview":
                p.add_argument("--sha256", required=True)
    a = parser.parse_args()
    try:
        if a.action == "prepare":
            result = prepare(a.file, a.work)
        else:
            result = check(
                a.file,
                a.job,
                getattr(a, "sha256", None),
                apply=a.action == "apply",
                verify=a.action == "verify",
                separate=a.independent,
            )
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(
            json.dumps({"status": "blocked", "reason": str(exc)}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
