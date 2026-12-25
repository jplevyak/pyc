# 249 — a method's name used in its class body called the method

**Status:** closed 2026-12-24. Found 2026-12-24 while testing
[186](186-duplicate-method-definitions-are-an-ambiguous-call.md). It was filed as "a
function as one method's default is refused beside an int default of another"; the int was
the method's own return value.

## Symptom

```python
class A:
    def f(self):
        return 2
    def d(self, x=f):       # refused: x holds {int, f}
        return x(self)

class V:
    def __str__(self):
        return "V"
    __repr__ = __str__      # refused, or ignored: see below

class B(Base):              # Base has a method g
    def f(self, x): ...
    g = f                   # silently Base's g. The same for a lambda or a module's function
```

## Cause

Two.

- The class body read `f` as `prototype.f`. A period send that is not marked partial calls
  what it finds when nothing else is needed, so a method that needs only `self` was called
  on the prototype. Marking it partial is wrong too: that binds the alias to the prototype,
  and `A(10).g(3)` then used the prototype's fields.
- A class attribute that holds a function answers a call only when dispatch finds no method
  of that name, and it finds an inherited one first, `object`'s included. So
  `__repr__ = lambda self: "x"` printed `<object>`, with no diagnostic.

## Fix

- `python_ifa_build_if1.cc`, `PY_name`: the name of a method that can be called with `self`
  alone is the function itself. Other methods keep the read, which already gave it.
- `lower_function_attributes` (`python_ifa_main.cc`): `g = f` and `g = lambda self: ...`
  become the `def` they amount to where the name may override an inherited method, is a
  special method, or where `f` is a static or class method or a function of the module. The
  two functions share one evaluation of each default. A name that something stores as an
  attribute stays an attribute.

Test: `tests/method_name_in_class_body.py`.

## What is left

- `g = deco(f)` that overrides an inherited method is still ignored
  ([250](../250-a-computed-class-attribute-does-not-override-a-method.md)).
- The second function would be read directly in every case if it did not type a class one
  pass sooner; see the last section of
  [ifa/170](../../ifa/issues/170-FA-contours-minted-on-transient-types-are-never-remerged.md).
