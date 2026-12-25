# 249 — a function as a method's default is refused beside an int default

**Status:** open. Found 2026-12-24 while testing
[186](closed/186-duplicate-method-definitions-are-an-ambiguous-call.md). A refusal of a valid
program, not a wrong answer.

## Symptom

```python
class A:
    def f(self):
        return 2

    def d1(self, x=f):
        return 1

    def d2(self, x=4):
        return x


print(A().f(), A().d2())    # CPython: 2 4
```

pyc: `expression holds both a number and an object, which has no representation:( int64 f )`,
at `d1`'s signature, although `d1` is never called.

## Cause

Not investigated. The two defaults belong to different methods and should not meet.

## Verification

The program prints `2 4` on both backends.
