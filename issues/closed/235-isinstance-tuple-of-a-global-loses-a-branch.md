# 235 — `isinstance(x, (A, B))` on a module global lost its true branch

**Closed 2026-12-23. Silent wrong answer, or an abort. Introduced by the
narrowing of [226](../226-a-constants-value-over-the-whole-ast-walk.md).**

```python
class A: pass
class B(A): pass
slot = None
def clear():
    global slot
    if isinstance(slot, (A, KeyError)):
        slot = None               # never ran
slot = B() if len("ab") == 3 else A()
clear()
print(slot is None)               # CPython: True.  pyc: False
```

## Cause

FA does not walk a side of such a test while nothing on it has reached the
operand; the operand's next type resumes the walk. The operand was found by
following the value back to its root, which for a loaded global was the global
itself. A global belongs to no function contour, so its next type resumed
nothing, and the branch was never analysed or compiled.

Naming the global was also wrong in itself: it can be stored between two loads,
so two loads are two values.

## Fix

`value_root` (fa.cc) stops at a load of a global or of an outer function's
variable: the loaded value is the root. And a side waits only when the operand
is this contour's own.

## Verification

`tests/isinstance_tuple_on_a_global.py` on both backends; gates and sweep in
[207](../207-core-library-batch.md), batch 6.
