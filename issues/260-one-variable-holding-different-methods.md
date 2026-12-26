# 260 — a variable that holds different methods, or a method and a function, is refused

**Status:** open. Split 2026-12-25 from
[255](closed/255-a-bound-method-kept-in-a-variable-from-one-of-several-classes.md). Refused, not
a wrong answer.

## Symptom

```python
class B:
    def g(self, x): return x + 1
    def h(self, x): return x + 2
def plain(x): return x + 100

for f in [B().g, B().h]:   # refused
    print(f(1))
for k in [B().g, plain]:   # refused
    print(k(1))
```

A list or table of callbacks takes this shape.

## Proposed fix

The value is a closure or a function's address. The closure's first slot holds the method's
name as a symbol, whose number both backends can compare. So: compare the value with each plain
function, then the first slot with each name, and in that arm make the method send of
issues/255 on the closure's object. The LLVM backend has such a chain for closures of
functions, where the first slot is an address.

## Verification

Both loops match CPython on both backends.
