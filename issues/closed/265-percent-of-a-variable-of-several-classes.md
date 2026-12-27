# 265 — `"%s" % x` is refused when `x` may be an object of several classes

**Status:** closed 2026-12-26. Found 2026-12-26 while fixing [264](264-repr-of-an-exception-is-object.md).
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

## Fix

With one conversion, the compiled code tests whether `x` is a tuple. If it is not, `x` is
converted and formatted itself. The test folds away where the analysis knows the answer.

Still refused: an `x` that may be a tuple or a str, which no tag tells apart at run time.

## Verification

`tests/percent_*` match CPython on both backends and under `--strict`.
