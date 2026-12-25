# 255 — a bound method kept in a variable is refused when its receiver has several classes

**Status:** open. Found 2026-12-25. Refused, not a wrong answer.

## Symptom

```python
class B:
    def g(self, x):
        return -1

class A(B):
    def g(self, x):
        return x

for o in [A(), B()]:
    m = o.g
    print(m(1), m(2))
```

Refused (ifa/102). With one call of `m` it works, because the read and the call are
then combined into a method call. Passing `o.g` to a function or keeping it in a list is
refused too.

Also refused: `o.g(1)` where one class defines `g` as a static method and another as an
ordinary one.

## Proposed fix

Call through the closure with the same arms as a method call, using the receiver the closure
holds. [ifa/220](../ifa/issues/220-codegen-calling-a-none-or-bound-method-union-has-no-arm.md)
is the related case of None or a bound method.

## Verification

The program above matches CPython on both backends.
