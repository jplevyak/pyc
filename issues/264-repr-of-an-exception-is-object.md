# 264 — `repr(e)` of an exception prints `<object>`

**Status:** open. Found 2026-12-26 while fixing
[262](closed/262-an-attribute-of-none-is-not-a-catchable-error.md). A silent wrong answer.

## Symptom

```python
try: raise ValueError("x")
except Exception as e: print(repr(e))   # CPython: ValueError('x').  pyc: <object>
```

Both backends. `str(e)` is right: the exception classes define `__str__` and no `__repr__`.

## Verification

`repr` of a builtin exception with none, one and several arguments, and of a user subclass,
matches CPython.
