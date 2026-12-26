# 265 — `"%s" % x` is refused when `x` may be an object of several classes

**Status:** open. Found 2026-12-26 while fixing [264](closed/264-repr-of-an-exception-is-object.md).
A refusal, not a wrong answer.

## Symptom

```python
class A:
    def __repr__(self): return "A!"
class C(A): pass
class R(A):
    def __repr__(self): return "R!"
class B(A):
    def __init__(self): self.y = 1
def pick(i): return A() if i == 0 else B() if i == 1 else C() if i == 2 else R()
for i in range(4): print("%r" % pick(i))
```

`cannot resolve the call to '__pyc_fmtargs__' ... no dispatch plan can tell the candidates apart`.
It is common with exceptions: `"err %s" % e` in an `except Exception as e` that catches several
classes. `str(e)`, f-strings, `format` and `"%d: %s" % (i, e)` work.

## Cause

`fmt % x` calls `x.__pyc_fmtargs__(n)`, which returns the tuple `(self,)`: a different type for
each class.

## Proposed fix

With one conversion, `x` is the argument itself unless it is a tuple. Test that, and pass `x` on
without the tuple.

## Verification

The program above and the exception case match CPython on both backends.
