# 232 — a class inheriting `__init__` past a mixin built an instance of the base

**Closed 2026-12-23. Silent wrong answer.**

```python
class Shape:
    def __init__(self, n): self.n = n
    def area(self): return 1
class Mixin:
    def area(self): return 7
class Mixed(Mixin, Shape): pass

m = Mixed(3)
print(type(m).__name__, m.area())   # CPython: Mixed 7.  pyc: Shape 1
```

## Cause

A class's constructor takes its parameters from its `__init__`. For an
inherited one, `gen_class_pyda` asked each base in turn for any `__init__` it
had, own or inherited. `Mixin` has `object`'s, so `Mixed` got a constructor of
no arguments. `Mixed(3)` did not match it, but matched the constructor of
`Shape`, a base of `Mixed`.

## Fix

Take the `__init__` of the first class in the MRO that defines one, as the
copy of the other inherited members in the same function does.

## Verification

`tests/inherited_init_follows_mro.py` on both backends. The full gates and the
corpus sweep are recorded in [207](../207-core-library-batch.md), batch 5.
