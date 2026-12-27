# 267 — an exception raised in a class's `__str__` is lost

**Status:** open. Found 2026-12-26 while fixing
[265](closed/265-percent-of-a-variable-of-several-classes.md). A silent wrong answer.

## Symptom

```python
class E(Exception): pass
class V:
    def __str__(self): raise E("in")
try: print(str(V()))
except E as e: print("caught", e)   # CPython: caught in.  pyc: not caught
```

Both backends, and the same for `f"{v}"`, `print(v)`, `"%s" % v` and `"{}".format(v)`.

## Cause

The compiler calls `__str__` itself for these and emits no exception check after the call.

## Proposed fix

Emit one where the program's own code makes the call. Measure what it costs: most programs
format strings often, and the check must fold away where no `__str__` can raise.

## Verification

The five forms above, and the same with `__repr__`, match CPython on both backends.
