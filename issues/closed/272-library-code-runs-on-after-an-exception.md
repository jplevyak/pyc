# 272 — library code does not stop when a function it calls raises

**Status:** closed 2026-12-26. Found 2026-12-26 with [271](271-sort-calls-key-more-than-once.md).
Silent wrong answers.

## Symptom

```python
def f(x):
    print("f", x)
    if x >= 2: raise E("at " + str(x))
    return x
try: print(list(map(f, [1, 2, 3])))
except E as e: print("caught", e)
```

CPython calls `f` twice and catches `at 2`. pyc calls it three times and catches `at 3`. `filter`
and `max(..., key=f)` are the same.

`x in l` and `l.index(x)` with an `__eq__` that raises: the exception is not caught by the `try`
around them. The program goes on with a wrong value and ends with an unhandled exception.

## Cause

Builtin-module code does not propagate a callee's exception (`emit_exc_check`): it runs on with a
meaningless value until its own caller checks. `sort` and `__callable_iter__` test `__pyc_exc__`
by hand. For `in`, the caller has no check either.

## Fix

- Library code gets the exception checks user code gets (`emit_exc_check`). They are not made
  after a subscript (the library indexes its own lists in range; those checks cost up to 40% of
  a sort) or after a primitive, which leaves no exception pending. The analysis removes the
  others in each contour whose callee cannot raise.
- What can raise is computed again over the library once the program is known: `any(xs)` can only
  because of the program's `__bool__`.
- Added where there was none, in user code too: after `in`, `set(xs)`, `dict(xs)` and `__iter__`,
  after a truth test in a program that defines `__bool__` or `__len__`, and after a dict or set
  display in one that defines `__hash__`.
- Library code that handles a pending exception itself (`generator.close`, the uncaught-exception
  printer) takes it out of the slot before it calls anything.

Two silent errors in user code had the same effect and are fixed too:

- A comprehension in a function or lambda had no exception target, so `[f(x) for x in xs]` went on
  calling an `f` that had raised.
- A function whose only raising code was a loop over a generator was taken as one that cannot
  raise, so its caller used a value that was never made.

The checks add about 8% to what the analysis builds. As first landed they made it up to 75% slower
(`datetime_datetime`), because every library function now reads the exception slot and three walks
in fa.cc took each of its uses, or of its AVars, once per function or contour: `foreach_var`,
`is_only_used_by_phy_or_phi` and `receiver_reads_correlated_field`. Each now asks once. The
analysis takes 10 to 15% longer than before the checks, and the emitted C did not change.

## Not covered

`{a} | {b}` hashes its elements again, where CPython keeps each hash.

## Verification

`tests/library_stops_at_raise*`, `comprehension_stops_at_raise`, `truth_test_that_raises`,
`sort_key_always_raises` and `next_and_iter_that_raise` match CPython on both backends.
