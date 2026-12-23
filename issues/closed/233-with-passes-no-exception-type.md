# 233 — `with` passed `__exit__` no exception type, and lost an exception from `__enter__`

**Closed 2026-12-23. Silent wrong answers.**

```python
class Tx:
    def __enter__(self): return self
    def __exit__(self, t, v, tb):
        print("commit" if t is None else "rollback")
try:
    with Tx(): raise ValueError("x")   # CPython: rollback.  pyc: commit
except ValueError: pass
```

## Cause

`build_if1_with_items` called `__exit__(None, e, None)`: when it was written
`type(e)` could not be compiled. It can since [219](219-class-values-type-and-getattr.md).
Three more things were wrong beside it:

- No check followed `__enter__`, so an exception from it ran the body, and the
  `try` around the statement did not see it.
- Nor did one follow `__exit__` when the statement ended normally.
- `with_stack` did not say which function a `with` was in. A `return` in a
  `def` nested in the body emitted the outer function's `__exit__` calls, which
  did not compile.

## Fix

One helper, `emit_with_exit`, makes every `__exit__` call, passes `type(e)`, and
checks for an exception. `return`, `break` and `continue` go through `emit_leave`,
which stops at the function and raises what an `__exit__` raises in what
encloses that `with`. The traceback is still always `None`.

`issubclass(t, X)`, the usual test on that type, needed [234](234-issubclass-at-run-time.md).

## Verification

`tests/with_exit_and_enter_exceptions.py`, `with_exit_gets_the_exception_type.py`,
`with_left_by_return_and_break.py`, on both backends. The full gates and the
corpus sweep are recorded in [207](../207-core-library-batch.md), batch 6.
