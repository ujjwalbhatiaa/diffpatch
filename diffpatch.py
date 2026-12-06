"""diffpatch: dependency-free unified-diff generator and applier.

Public API:
    unified_diff(old_lines, new_lines, fromfile="a", tofile="b") -> str
    apply_patch(old_lines, patch_text) -> list[str]
CLI:
    python diffpatch.py diff OLD NEW [-o PATCH]
    python diffpatch.py apply ORIGINAL PATCH [-o OUT]
"""
from __future__ import annotations

import difflib
import sys
from dataclasses import dataclass


def unified_diff(old_lines, new_lines, fromfile="a", tofile="b"):
    """Return a unified diff string between two lists of lines."""
    diff = difflib.unified_diff(
        old_lines, new_lines, fromfile=fromfile, tofile=tofile, lineterm=""
    )
    return "\n".join(diff) + ("\n" if old_lines != new_lines or True else "")


@dataclass
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: list  # [(' ', s) | ('-', s) | ('+', s)]


class PatchError(ValueError):
    """Raised when a patch is malformed or does not apply cleanly."""


def _parse_hunk_header(line):
    # @@ -old_start,old_count +new_start,new_count @@
    if not (line.startswith("@@ -") and "@@" in line[3:]):
        raise PatchError(f"bad hunk header: {line!r}")
    body = line[4 : line.index("@@", 4)].strip()
    old_part, new_part = body.split(" +")
    def _parse(part):
        if "," in part:
            a, b = part.split(",", 1)
            return int(a), int(b)
        return int(part), 1
    old_start, old_count = _parse(old_part)
    new_start, new_count = _parse(new_part)
    return old_start, old_count, new_start, new_count


def parse_patch(patch_text):
    """Parse unified-diff text into (fromfile, tofile, [Hunk])."""
    lines = patch_text.splitlines()
    fromfile = tofile = None
    hunks = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("--- "):
            fromfile = line[4:].strip()
        elif line.startswith("+++ "):
            tofile = line[4:].strip()
        elif line.startswith("@@"):
            old_start, old_count, new_start, new_count = _parse_hunk_header(line)
            i += 1
            body = []
            while i < len(lines) and lines[i][:1] in (" ", "-", "+", "\\"):
                if lines[i].startswith("\\"):
                    i += 1
                    continue
                body.append((lines[i][0], lines[i][1:]))
                i += 1
            hunks.append(Hunk(old_start, old_count, new_start, new_count, body))
            continue
        i += 1
    if not hunks:
        raise PatchError("no hunks found in patch")
    return fromfile, tofile, hunks


def apply_patch(old_lines, patch_text):
    """Apply a unified diff to old_lines; return the new list of lines.

    Raises PatchError if any context or removed line does not match.
    """
    try:
        _, _, hunks = parse_patch(patch_text)
    except PatchError as exc:
        if "no hunks" in str(exc):
            return list(old_lines)
        raise
    out = []
    cursor = 0  # index into old_lines
    for hunk in hunks:
        start = hunk.old_start - 1 if hunk.old_count else hunk.old_start
        if start < cursor:
            raise PatchError("overlapping hunks")
        out.extend(old_lines[cursor:start])
        cursor = start
        for tag, text in hunk.lines:
            if tag == " ":
                if cursor >= len(old_lines) or old_lines[cursor] != text:
                    raise PatchError(f"context mismatch at line {cursor + 1}")
                out.append(text)
                cursor += 1
            elif tag == "-":
                if cursor >= len(old_lines) or old_lines[cursor] != text:
                    raise PatchError(f"removal mismatch at line {cursor + 1}")
                cursor += 1
            elif tag == "+":
                out.append(text)
    out.extend(old_lines[cursor:])
    return out


def _read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read().splitlines()


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) < 3 or argv[0] not in ("diff", "apply"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    cmd, a, b = argv[0], argv[1], argv[2]
    out_path = argv[argv.index("-o") + 1] if "-o" in argv else None
    try:
        if cmd == "diff":
            result = unified_diff(_read(a), _read(b), fromfile=a, tofile=b)
        else:
            with open(b, "r", encoding="utf-8") as fh:
                patch_text = fh.read()
            result = "\n".join(apply_patch(_read(a), patch_text)) + "\n"
    except (OSError, PatchError) as exc:
        print(f"diffpatch: {exc}", file=sys.stderr)
        return 1
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(result)
    else:
        sys.stdout.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
