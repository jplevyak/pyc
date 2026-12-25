# 250 — a computed class attribute does not override an inherited method

**Status:** closed 2026-12-25. Found 2026-12-24 with
[249](249-a-methods-name-in-its-class-body-calls-it.md). A silent wrong answer. What is
refused is [252](../252-a-class-attribute-whose-function-the-class-does-not-tell.md);
[251](251-a-call-that-chooses-between-a-captured-function-and-a-method.md) is closed.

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

## Fix

The class decides, not the value. The first class of the MRO that defines `g` either defines
a method or binds a value, and the frontend records the second on the class's prototype
(`Sym::value_attrs`, `python_ifa_unset.cc`).

- **Analysis** (`period_bindings`, `fa_prims.cc`). Such a receiver reads its slot and is never
  dispatched to a base's method. A function there binds the receiver, one with captured
  variables too, unless some code stores an attribute of that name on an instance
  (`bound_value_attrs`). `super().g` reads the parent's prototype, and `C.g` binds nothing.
  One read may bind the value for some receivers and the selector for others. The closure
  holds the union of each, so the call reads the two pairs from restricted temporaries
  (`partial_application`): paired freely, a base's method ran on the class that hides it.
- **After cloning** (`split_bound_value_reads`, `inline.cc`). A function with captured
  variables is an object in the slot. The read becomes a load of the slot and a closure of
  that value and the receiver.
- **Codegen** (`poly_dispatch_classtag_targets`). A class with such an attribute has no method
  slot of that name, so its arm of a dispatch calls the function directly.
- **Lowering** (`python_ifa_main.cc`). `g = deco(g)` keeps the def under a hidden name
  (issues/186). An operator, `__iter__` and `__next__` call by dispatch without reading an
  attribute, so the value moves to a private name and a method of the known signature calls
  it. A class that binds the name of a base's property takes the default accessors.

## Verification

`tests/computed_class_attribute.py` on both backends.
