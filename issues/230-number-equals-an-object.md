# 230 — `5 == obj` does not ask the object

**Status:** open, filed 2026-12-23, found while fixing
[228](closed/228-return-notimplemented.md).

## Symptom

```python
class P:
    def __init__(self, x):
        self.x = x
    def __eq__(self, o):
        return self.x == o

print(5 == P(5), "a" == P("a"), 5 != P(5))
```

CPython prints `True True False`; pyc prints `False False True`, with no
warning, also under `--strict`. `P(5) == 5` is right, and all of it is right
in a program that mentions `NotImplemented`.

`5 < P(5)` and `"s" + P(5)` are refused at compile time rather than wrong.

## Cause

`int.__eq__` and its like answer False for any operand that is not a number
(`__pyc__/02_numeric.py`). CPython's return NotImplemented, and the operator
goes on to `P.__eq__`.

## Direction

Issue 228's `builtin_operators_defer` does this for the programs it covers.
Without NotImplemented in the program there is no second step to protect
against, so the builtin's method can call the operand's reflected method
directly, as `int.__add__` already calls `__radd__`.
