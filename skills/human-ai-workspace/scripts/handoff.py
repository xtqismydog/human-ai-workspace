#!/usr/bin/env python3
"""Preview a portable handoff. Only --out writes a new ZIP outside the project.

Use a quiet local project. Review every selected file for private content.
Name checks cannot detect secrets in an otherwise ordinary document.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
import zipfile


SENSITIVE = re.compile(
    r"(?i)(?:^|[-._ ])(?:credentials?|secrets?|passwords?|passwd|tokens?|oauth|auth|"
    r"(?:api|private|access)[-_ ]?keys?|id_(?:rsa|dsa|ecdsa|ed25519)|authorized_keys|"
    r"service[-_ ]?account|cookies?)(?:$|[-._ ])|\.(?:pem|key|p12|pfx|jks|kdbx|keystore)$")


def _safe_name(name):
    if (not name or name.startswith(".") or name.endswith((" ", ".")) or ":" in name
            or any(ord(c) < 32 for c in name) or PureWindowsPath(name).is_reserved()
            or SENSITIVE.search(name)):
        raise ValueError("Refusing hidden, sensitive or unsafe path component")


def _local(value):
    if not value or value.replace("\\", "/").startswith("//") or ".." in Path(value).parts:
        raise ValueError("Expected a local path without traversal")
    return Path(os.path.abspath(value))


def _check(path, directory=True, selected=False):
    info = path.lstat()
    flags = stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE
    if selected:
        flags |= stat.FILE_ATTRIBUTE_HIDDEN
    if (getattr(info, "st_file_attributes", 0) & flags or
            not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)
            or (not directory and info.st_nlink != 1)):
        raise ValueError("Refusing link, offline or hidden entry, or unexpected file type")
    return info


def _folder(path):
    for part in (*reversed(path.parents), path):
        _check(part)
    return path.resolve(strict=True)


def _select(root, value):
    path = root
    parts = value.replace("\\", "/").split("/")
    for i, part in enumerate(parts):
        _safe_name(part)
        path = path / part
        info = _check(path, i < len(parts) - 1, selected=True)
    return path, info


def _digest(stream, target=None, limit=None):
    digest, count = hashlib.sha256(), 0
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        count += len(chunk)
        if limit is not None and count > limit:
            raise ValueError("Selected file grew during handoff")
        digest.update(chunk)
        if target is not None:
            target.write(chunk)
    return digest.hexdigest()


def _archive(stream, root, rows, stats):
    hashes = {}
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as out:
        for row, before in zip(rows, stats):
            path, current = _select(root, row["source"])
            if (not os.path.samestat(before, current) or current.st_size != before.st_size
                    or current.st_mtime_ns != before.st_mtime_ns):
                raise ValueError("Selected file changed before handoff")
            with path.open("rb") as src, out.open(row["member"], "w") as dst:
                if not os.path.samestat(before, os.fstat(src.fileno())):
                    raise ValueError("Selected file was replaced")
                hashes[row["member"]] = _digest(src, dst, row["bytes"])
                after = os.fstat(src.fileno())
                if (after.st_size, after.st_mtime_ns) != (before.st_size, before.st_mtime_ns):
                    raise ValueError("Selected file changed during handoff")
        sums = "".join(f"{h}  {name}\n" for name, h in hashes.items()).encode("utf-8")
        out.writestr("SHA256SUMS", sums)
    stream.seek(0)
    with zipfile.ZipFile(stream) as check:
        if check.namelist() != [*hashes, "SHA256SUMS"] or check.read("SHA256SUMS") != sums:
            raise ValueError("ZIP manifest mismatch")
        for name, expected in hashes.items():
            with check.open(name) as saved:
                if _digest(saved) != expected:
                    raise ValueError("ZIP SHA-256 mismatch")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", required=True, help="Local project directory")
    parser.add_argument("--brief", required=True, help="Self-contained UTF-8 Markdown file relative to root")
    parser.add_argument("--include", action="append", default=[], help="Another relative file, repeatable")
    parser.add_argument("--out", help="New external .zip path, relative to the working directory or absolute")
    parser.add_argument("--max-mib", type=int, default=8, help="Raw input size cap in whole MiB (default 8)")
    args = parser.parse_args(argv)
    rows, stats, names = [], [], set()
    result = {"status": "error", "files": rows, "total_bytes": 0, "limit_bytes": args.max_mib * 2**20}
    try:
        root = _folder(_local(args.root))
        if args.max_mib < 1 or not args.brief.lower().endswith((".md", ".markdown")):
            raise ValueError("Expected a positive size cap and Markdown brief")
        for i, value in enumerate([args.brief, *args.include]):
            path, info = _select(root, value)
            rel = path.relative_to(root).as_posix()
            if rel.casefold() in names:
                raise ValueError("Duplicate selection")
            names.add(rel.casefold())
            stats.append(info)
            rows.append({"source": rel, "member": "files/" + rel if i else "START.md", "bytes": info.st_size})
            result["total_bytes"] += info.st_size
        if result["total_bytes"] > result["limit_bytes"]:
            result["excess_bytes"] = result["total_bytes"] - result["limit_bytes"]
            raise ValueError("Raw inputs exceed limit. Select fewer files or raise --max-mib")
        brief = (root / rows[0]["source"]).read_text(encoding="utf-8-sig")
        if not brief.strip() or "\0" in brief:
            raise ValueError("Expected a nonempty plain-text brief")
        if args.out is not None:
            target = _local(args.out)
            _safe_name(target.name)
            dest = _folder(target.parent) / target.name
            if dest.suffix.lower() != ".zip" or dest.is_relative_to(root):
                raise ValueError("Use a new .zip path outside the project")
            with dest.open("x+b") as stream:
                result["output_verified"] = False
                _archive(stream, root, rows, stats)
            result["output_verified"] = True
        result["status"] = "verified" if args.out is not None else "preview"
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        result["error"] = str(exc) if type(exc) is ValueError else type(exc).__name__
    print(json.dumps(result, ensure_ascii=True))
    return 2 if result["status"] == "error" else 0


if __name__ == "__main__":
    sys.exit(main())
