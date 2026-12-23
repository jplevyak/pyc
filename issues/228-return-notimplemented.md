# 228 — `return NotImplemented` does not compile

**Status:** open, filed 2026-12-23 from
[207](207-core-library-batch.md) (datetime).

## Symptom

```python
class V:
    def __add__(self, o):
        if isinstance(o, V):
            return V()
        return NotImplemented
```

When the last line is reachable for some caller, pyc refuses it: "illegal
primitive argument type expression illegal: unknown_type". Until 2026-12-23
the compiler segfaulted there: the message named the call's result, and a
`reply` has none (`add_send_edges_pnode`, fa.cc). When every caller's type
folds the branch away it compiles, but one shape still reaches the C compiler
and fails with `unknown type name '_CG_unknown_type'`.

It is the documented way to write an operator, so ordinary CPython classes
use it. `pyc_lib/datetime.py` raises the TypeError itself instead.

## Direction

In an operator method, `return NotImplemented` means "take the reflected
method", which `object.__add__` already does for a class without `__add__`
(`__pyc__/00_runtime.py`). So lower it, inside `__add__(self, x)`, to
`return x.__radd__(self)`, and in the reflected method to CPython's TypeError.
Types then decide it statically, with no sentinel value.

`__eq__` and the orderings reflect to each other, so there the rule has to
stop after one step: `a == b` falls back to `b == a`, then to identity.

`x.__add__(y)` called by name and `is NotImplemented` tests do see the value.
They should stay refused.

## Verification

The shapes above on both backends and `--strict`, then the corpus sweep.
