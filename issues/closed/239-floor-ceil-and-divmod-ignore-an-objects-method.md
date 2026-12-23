# 239 — `math.floor`, `ceil`, `trunc` and `divmod` ignored an object's own method

**Closed 2026-12-23. Silent wrong answers.**

`math.ceil(x)` took `float(x)` and rounded that, whatever `x.__ceil__` says, and
an int past 2^53 lost its low bits on the way. `divmod(a, b)` was always
`(a // b, a % b)`.

Now an int is returned as it is; an object with `__floor__`, `__ceil__` or
`__trunc__` is asked; and `divmod` calls `a.__divmod__(b)`, else
`b.__rdivmod__(a)`, when there is one. The tests fold per contour, so an int or
float call is what it was.

Test: `tests/floor_ceil_divmod_of_an_object.py`. Gates and sweep in
[207](../207-core-library-batch.md), batch 7.
