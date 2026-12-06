# diffpatch

A dependency-free unified-diff generator and applier in pure Python, with a CLI.

## Features

- `unified_diff(old, new)` generates standard unified diffs (headers, hunks, context).
- `apply_patch(old, patch_text)` applies a patch strictly: any context or removal
  mismatch raises `PatchError` instead of silently producing wrong output.
- Handles empty files, blank lines, Unicode, and multi-hunk patches.
- CLI for shell pipelines: `diff`, `apply`, `-o` output flag.

## Usage

```bash
python diffpatch.py diff old.txt new.txt -o change.patch
python diffpatch.py apply old.txt change.patch -o updated.txt
```

```python
from diffpatch import unified_diff, apply_patch
patch = unified_diff(old_lines, new_lines, fromfile="a.txt", tofile="b.txt")
new_lines = apply_patch(old_lines, patch)
```

## Tests

```bash
python -m unittest test_diffpatch -v
```

22 tests covering round-trips (insert, delete, replace, multi-hunk, Unicode,
blank lines), strict error cases, and the CLI.
