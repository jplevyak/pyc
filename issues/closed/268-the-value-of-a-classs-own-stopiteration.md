# 268 — the value of a StopIteration that a class's own `__next__` raises is None

**Status:** closed 2026-12-27. Found 2026-12-26 while fixing
[266](266-a-generators-return-value-is-none.md). A silent wrong answer.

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

Two more effects of the same look-ahead, both wrong:

- A `__next__` that raised a subclass of StopIteration ended the program at a bare `next()`.
- `next(c)` after a loop had finished `c` did not call `__next__` again.

## Fix

`next(c)` and `c.__next__()` call the class's own `__next__`, and what it raises passes through.
Only a loop and `next(c, default)` look ahead, and an exhausted answer is not remembered. The
library's own iterators are asked first, as before (`__pyc_next__`).

## Not covered

- A program that reads `e.value` where one StopIteration holds a string and another an int is
  refused, where it was wrong: all of them share the exception slot (issues/172).
- `yield from` an iterator class of the program's own is refused, as before.
- An iterator class whose `__next__` always raises is refused in a loop, as before.

## Verification

`tests/next_calls_the_classs_own.py` and `tests/next_stop_iteration_subclass.py` match CPython on
both backends.
