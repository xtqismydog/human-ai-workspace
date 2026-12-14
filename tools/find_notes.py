#!/usr/bin/env python3
"""Search selected UTF-8 Markdown entries. Never crawls, indexes or follows links.

Use quiet local folders. Excerpts and project names may contain private text.
"""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys


ENTRIES = ("README.md", "PROJECT_CARD.md", "review/current/ACCEPTANCE_NOTE.md")


def _note(value):
    parts = value.replace("\\", "/").split("/")
    if (":" in value or "\0" in value or not value.lower().endswith(".md")
            or any(not p or p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved()
                   for p in parts)):
        raise argparse.ArgumentTypeError("Use a relative Markdown path inside each project")
    return "/".join(parts)


def _check(path, directory):
    info = path.lstat()
    flags = getattr(info, "st_file_attributes", 0)
    if (flags & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE)
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)):
        raise ValueError("Linked, offline or unexpected file type")
    return info


def _opener(path, flags):
    return os.open(path, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))


def _visible(line):
    # Keep link labels. Skip destinations, including paths with parentheses.
    text = []
    depth = 0
    for i, char in enumerate(line):
        if depth:
            if line[i - 1] != "\\":
                depth += (char == "(") - (char == ")")
        elif char == "(" and i and line[i - 1] == "]":
            depth = 1
        else:
            text.append(char)
    line = re.sub(r"\]\[[^\]]*\]", "]", "".join(text))
    line = re.sub(r"<[^>]*>", "", line)
    # Cut uncertain tails rather than guess where a bare path with spaces ends.
    line = re.split(r"(?:[a-zA-Z][a-zA-Z0-9+.-]*://|[a-zA-Z]:[\\/]|\\{2}|(?<![a-zA-Z0-9_.-])/)", line, 1)[0]
    return " ".join(line.split())


def _lines(stream):
    fence, heading, comment = "", "", False
    for number, raw in enumerate(stream, 1):
        if fence:
            end = raw.strip()
            if len(end) >= len(fence) and set(end) == {fence[0]}:
                fence = ""
            continue
        if not comment and (raw.startswith(("    ", "\t")) or re.match(r"^ {0,3}\[[^]]+\]:", raw)):
            continue
        line = ""
        while raw:
            if comment:
                _, end, raw = raw.partition("-->")
                comment = not end
            else:
                before, start, raw = raw.partition("<!--")
                line += before
                comment = bool(start)
        marker = re.match(r"^ {0,3}(\x60{3,}|~{3,})", line)
        if marker:
            fence = marker[1]
            continue
        title = re.match(r"^ {0,3}#{1,6}\s+(.*)", line)
        text = _visible(title[1] if title else line)
        if title:
            heading = text[:80]
        if text:
            yield number, heading, text


def search(roots, query, notes=(), limit=5):
    query = query.strip().casefold()
    if not query or limit < 1:
        raise ValueError("Supply a nonempty query and a positive limit")
    entries = dict.fromkeys((*ENTRIES, *(_note(n) for n in notes)))
    result = {"status": "ok", "matches": [], "issues": [], "truncated": False}
    for value in roots:
        if not value or str(value).replace("\\", "/").startswith("//"):
            raise ValueError("Use an explicit local project folder")
        root = Path(os.path.abspath(value))
        project = root.name or "project"
        name = "."
        try:
            for folder in (*reversed(root.parents), root):
                _check(folder, True)
        except (OSError, ValueError) as exc:
            result["status"] = "partial"
            result["issues"].append({"project": project, "path": name, "error": type(exc).__name__})
            continue
        for name in entries:
            target = root / name
            try:
                for folder in reversed(Path(name).parents):
                    if folder != Path("."):
                        _check(root / folder, True)
                before = _check(target, False)
                with open(target, "r", encoding="utf-8-sig", opener=_opener) as stream:
                    if not os.path.samestat(before, os.fstat(stream.fileno())):
                        raise ValueError("File changed")
                    for number, heading, text in _lines(stream):
                        pos = text.casefold().find(query)
                        if pos < 0:
                            continue
                        if len(result["matches"]) == limit:
                            result["truncated"] = True
                            return result
                        start = max(0, pos - 40)
                        excerpt = ("…" if start else "") + text[start:start + 140]
                        if len(text) > start + 140:
                            excerpt += "…"
                        result["matches"].append({"project": project, "path": name,
                                                 "line": number, "heading": heading, "excerpt": excerpt})
            except FileNotFoundError:
                continue
            except (OSError, ValueError) as exc:
                result["status"] = "partial"
                result["issues"].append({"project": project, "path": name, "error": type(exc).__name__})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", action="append", required=True, help="Project root, repeatable")
    parser.add_argument("--query", required=True, help="Case-insensitive literal substring")
    parser.add_argument("--note", type=_note, action="append", default=[],
                        help="Additional relative Markdown entry in each project, repeatable")
    parser.add_argument("--limit", type=int, default=5, help="Maximum matches across projects")
    args = parser.parse_args(argv)
    try:
        result = search(args.root, args.query, args.note, args.limit)
    except (ValueError, OSError):
        parser.error("Use local project roots, a nonempty query and a positive limit")
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return int(bool(result["issues"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())
