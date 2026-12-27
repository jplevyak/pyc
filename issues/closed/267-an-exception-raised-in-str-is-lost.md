# 267 — an exception raised in a class's `__str__` is lost

**Status:** closed 2026-12-26. Found 2026-12-26 while fixing
[265](265-percent-of-a-variable-of-several-classes.md). A silent wrong answer.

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

## Fix

In a program that defines `__str__`, `__repr__` or `__format__`, the compiler emits an exception
check after each such call it makes (`emit_text_check`). It comes before anything is written, so
`print("a", v)` has printed `a ` when the exception leaves, as in CPython. The optimiser removes
the checks where the methods called cannot raise. Over the 17 corpus programs that define one of
these methods the generated C grows by less than 1%, and compile time does not measurably change.

A list, tuple, dict or set that holds such an object is covered by the check on its own text.

Found and fixed with it: `f"{v}"` and `"{}".format(v)` called `__str__` where the class has its
own `__format__`.

`assert x, v` makes the message when the assertion fails, where CPython makes it when the message
is shown; an exception from it gives way to the AssertionError.

## Verification

`tests/str_that_raises_*` and `tests/format_method_with_empty_spec` match CPython on both backends
and under `--strict`.
