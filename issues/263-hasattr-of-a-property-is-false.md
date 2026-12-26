# 263 — `hasattr(o, "x")` is False when `x` is a property

**Status:** open. Found 2026-12-26 while fixing
[262](closed/262-an-attribute-of-none-is-not-a-catchable-error.md). A silent wrong answer.

## Symptom

```python
class A:
    def __init__(self): self._x = 1
    @property
    def x(self): return self._x
print(hasattr(A(), "x"))   # CPython: True.  pyc: False
```

Both backends. A property is read through `__pyc_get_x__`, and the `has_attr` primitive looks
for a field or method named `x`. `getattr(o, "x", default)` asks the same question, so it
returns the default.

## Verification

The program above, `getattr` with a default, and a class with no such property match CPython.
