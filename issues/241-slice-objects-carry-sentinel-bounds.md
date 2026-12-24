# 241 — a slice given to `__getitem__` has made-up bounds, and no `start`

**Status:** open. Found 2026-12-23 writing `pprint`.

For a class with its own `__getitem__(self, k)`, `a[1:]` passes a `slice` whose
missing bounds are filled in: 1, 2147483647, 1, where CPython has 1, None, None.
The class (`__pyc__/03_slice.py`) names its fields `lower`, `upper` and `step`.

- `print(k)` shows `<instance>`. **Silent.** Giving it a `__repr__` would print
  `slice(1, 2147483647, 1)`, so that waits for the bounds.
- `k.step` is 1 where CPython has None. **Silent.**
- `k.start`, `k.stop`, `slice(1, 2)` and `slice(None, 2, None)` are compile errors.

`isinstance(k, slice)` works.

**Fix.** Name the fields as CPython does and keep None for a missing bound where
the slice reaches a user's `__getitem__`. The builtin sequences' `__pyc_getslice__`
takes ints and can keep the sentinels.
