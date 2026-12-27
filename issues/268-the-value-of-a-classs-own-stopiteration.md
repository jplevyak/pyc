# 268 — the value of a StopIteration that a class's own `__next__` raises is None

**Status:** open. Found 2026-12-26 while fixing
[266](closed/266-a-generators-return-value-is-none.md). A silent wrong answer.

## Symptom

```python
class C:
    def __init__(self): self.i = 0
    def __iter__(self): return self
    def __next__(self):
        self.i += 1
        if self.i > 1: raise StopIteration("why")
        return self.i
c = C()
next(c)
try: next(c)
except StopIteration as e: print(e.value)   # CPython: why.  pyc: None
```

## Cause

`__pyc_iterator__.__pyc_more__` (`__pyc__/00_runtime.py`) catches the class's StopIteration, and
`next()` raises a new one. Keeping `e.value` there reads the program's one exception slot, which
holds every StopIteration (issues/172), so the value would be typed with all of theirs.

## Verification

The program above, beside a generator with an int return value, matches CPython.
