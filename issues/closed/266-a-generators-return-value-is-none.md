# 266 — a generator's `return` value is None in the StopIteration `next` raises

**Status:** closed 2026-12-26. Found 2026-12-26 while fixing [264](264-repr-of-an-exception-is-object.md).
A silent wrong answer.

## Symptom

```python
def g():
    yield 1
    return 5
it = g()
next(it)
try: next(it)
except StopIteration as e: print(e.value)   # CPython: 5.  pyc: None
```

Both backends.

## Cause

`g.__next__()` was right. The builtin `next()` asks `__pyc_more__` first and raised a
`StopIteration()` of its own, without the value.

## Fix

It raises `StopIteration(it.__pyc_return_value__())`, which is None for every iterator that is
not a generator.

Not covered: a StopIteration a class's own `__next__` raises with a value
([268](../268-the-value-of-a-classs-own-stopiteration.md)); a second `next()` after the end, which
gives the value again where CPython gives None; and several generators with return values of
different types in one program (issues/172).

## Verification

`tests/next_*` match CPython on both backends and under `--strict`.
