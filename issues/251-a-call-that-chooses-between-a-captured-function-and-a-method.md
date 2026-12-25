# 251 — a call that chooses between a captured function and a method is refused

**Status:** open. Found 2026-12-25 with
[250](closed/250-a-computed-class-attribute-does-not-override-a-method.md). Refused, not a
wrong answer.

## Symptom

```python
def make(n):
    def m(self, x):
        return x + n
    return m

class Base:
    def g(self, x):
        return -1

class A(Base):
    g = make(len(sys.argv))

for o in [A(), Base()]:
    print(o.g(1))       # CPython: 2, -1.   pyc: mismatched field sizes
```

`A().g(1)` and `Base().g(1)` alone compile. Three more forms are refused:

- `g = one if c else two`, where `c` is known only at run time: the class does not tell which
  function to call.
- `__init__`, `__new__` or `__call__` as the result of a call. Each gets a wrapper that needs
  the parameters, and a call's result does not show them.

## Cause

The bound method's function field would hold a pointer for one class and nothing (a selector)
for the other. The call has an arm per class (`poly_dispatch_classtag_targets`), but the arm
for `A` would have to load the function from `A`'s slot.

## Proposed fix

Load the slot in that class's arm, in both backends, and let the clone pass accept the mixed
field when every use of the closure is such a call. For the run-time choice, compare the
slot's value in the arm.

## Verification

The program above prints `2` and `-1` on both backends.
