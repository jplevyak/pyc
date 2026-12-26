# 266 — a generator's `return` value is None in the StopIteration `next` raises

**Status:** open. Found 2026-12-26 while fixing [264](closed/264-repr-of-an-exception-is-object.md).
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

## Verification

The program above, and one with a str value, match CPython.
