# 256 — a user-defined `__new__` is never called

**Status:** closed 2026-12-25. Found the same day. It was **a silent wrong answer**.

## Symptom

```python
class Node:
    def __new__(cls):
        print("new")
        return super().__new__(cls)
n = Node()              # CPython prints "new".   pyc printed nothing
```

The class's own `__new__` wrapper, which clones the prototype and calls `__init__`, was the
one that ran. `cls.created += 1` in a `__new__` counted nothing, and a singleton was refused.

## Fix

A source lowering (`NewLowering`, `python_ifa_main.cc`), with no change to the analysis or
the backends. The class gets a metamethod `__call__`, which replaces the call of the class as
an enum's does. It calls the user's function, then `__init__` on the result when that is an
instance of the class, dispatched on the result's own class, so a factory that returns a
subclass's instance runs the subclass's `__init__`. `super().__new__(cls)` is the next
`__new__` in the MRO, or a new instance of `cls`. `cls.__new__(cls)` and `C.__new__(C)` in a
program without a `__new__` of its own make an instance without `__init__`.

`__new__` and `__init__` each fill their own defaults. When both have the same parameters with
constant defaults, or `__new__` ignores its `*args, **kwargs`, the class is called with that
signature. Otherwise it is called through `*args`.

The abstract-class check is made where the instance is, and extra arguments to
`object.__new__` raise its TypeError.

## Refused

- A `__new__` in a class that derives from a builtin type (`int`, `tuple`, an exception).
- `super().__new__` in cooperative multiple inheritance, where it means a different class for
  a subclass.
- A keyword argument to a class whose `__new__` and `__init__` have different parameters or
  defaults.
- `X.__new__(X)`, with X a class known only at run time, where some class defines its own.

## Not covered

`copy.copy` and `copy.deepcopy` clone the object. CPython calls `__new__`, so a copied
singleton is the singleton there and a new object here.

## Verification

`tests/new_*.py`, on both backends and under `--strict`.
