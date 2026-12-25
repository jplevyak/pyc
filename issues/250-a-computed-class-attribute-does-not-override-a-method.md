# 250 — a computed class attribute does not override an inherited method

**Status:** open. Found 2026-12-24 with
[249](closed/249-a-methods-name-in-its-class-body-calls-it.md). A silent wrong answer.

## Symptom

```python
def deco(fn):
    return fn

class Base:
    def g(self, x):
        return "base"

class A(Base):
    def f(self, x):
        return "f"
    g = deco(f)

print(A().g(1))     # CPython: f.   pyc: base, also under --strict
```

## Cause

A method call dispatches on the methods named `g`, and `Base.g` matches. A class attribute
that holds a function is looked at only when no method does. 249 turned the forms whose
function is known from the source into methods; here it is the result of a call.

## Proposed fix

As for a decorated method (`hoist_decorated_method`, issues/007): keep the value in a
variable and define `g` as a method that calls it. That needs the parameters of the result,
which a decorator may change. Where they are not known, refuse the class rather than ignore
the attribute.

## Verification

The program prints `f` on both backends, or is refused.
