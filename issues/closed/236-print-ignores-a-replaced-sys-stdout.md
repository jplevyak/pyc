# 236 — `print` ignored a replaced `sys.stdout`

**Closed 2026-12-23. Silent wrong answer.**

`sys.stdout = io.StringIO()` compiled, and `print` still wrote to the terminal:
it writes to file descriptor 1.

## Fix

That is the same thing until the program stores to `sys.stdout`. When some
module does, or names `contextlib.redirect_stdout`, each `print()` with no
`file=` in the program gets `file=sys.stdout` (`lower_print_targets`,
python_ifa_dataclass.cc). Other programs are unchanged.

Not covered: `input()`'s prompt, and `print(..., file=None)`, a compile error.

## Verification

`tests/print_follows_sys_stdout.py`, `contextlib_redirect.py`, on both backends;
gates and sweep in [207](../207-core-library-batch.md), batch 6.
