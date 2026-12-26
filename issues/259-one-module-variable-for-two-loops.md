# 259 — one module-level variable used by two loops keeps both types

**Status:** open. Found 2026-12-25. Refused, not a wrong answer.

## Symptom

```python
class A:
    def __init__(self, v): self.v = v
    def __radd__(self, o): return self.v + o
class C:
    v = 7

for x in [A(3), C()]:
    print(x.v)
for x in [A(1)]:
    print(4 + x)
```

`illegal call argument type 'x' illegal: C` at the last line, where `x` is always an `A`. The
same code inside a function compiles, and so does a second variable name.

## Verification

The program above matches CPython on both backends.
