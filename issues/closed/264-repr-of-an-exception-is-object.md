# 264 — `repr(e)` of an exception prints `<object>`

**Status:** closed 2026-12-26. Found 2026-12-26 while fixing
[262](262-an-attribute-of-none-is-not-a-catchable-error.md). A silent wrong answer.

## Symptom

```python
try: raise ValueError("x")
except Exception as e: print(repr(e))   # CPython: ValueError('x').  pyc: <object>
```

Both backends. `str(e)` is right: the exception classes define `__str__` and no `__repr__`.

## Fix

`BaseException.__repr__` is `Name(arguments)`. `args` is still a str, not a tuple, and a flag says
whether an argument was given. With it came:

- `str(KeyError("k"))` is `'k'` with its quotes, as in CPython; it was `k`.
- A class whose own `__init__` does not call the builtin one shows the arguments it was called
  with: `str(E(4))` was empty and is `4` (`inject_exception_args`).
- An OSError from a failed call shows `FileNotFoundError(2, 'No such file or directory')`.

Not covered:

- Several arguments (`ValueError("a", 1)`) are refused, and `e.args` is a str. A tuple there makes
  a program that raises one class with a str and an int untypeable.
- A parameter of such an `__init__` left to its default is shown, which CPython does not do, and
  `*args` are not shown.
- `SystemExit()` shows `SystemExit(0)`; `IOError` shows its own name, not `OSError`.

## Verification

`tests/exception_repr*` match CPython on both backends and under `--strict`.
