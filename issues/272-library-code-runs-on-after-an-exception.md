# 272 — library code does not stop when a function it calls raises

**Status:** open. Found 2026-12-26 with [271](271-sort-calls-key-more-than-once.md).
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

## Proposed fix

Give library code the checks user code gets, where the callee can raise: a call of a function
value, or of a method a user class can define. The post-analysis fold removes them where nothing
can raise. Measure code size and speed on the corpus first; the hand-written tests then go.

## Verification

The programs above match CPython on both backends, with a call log.
