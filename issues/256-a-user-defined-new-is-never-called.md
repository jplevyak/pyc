# 256 — a user-defined `__new__` is never called

**Status:** open. Found 2026-12-25. **A silent wrong answer.**

## Symptom

```python
class Node:
    def __new__(cls):
        print("new")
        return super().__new__(cls)
n = Node()              # CPython prints "new".   pyc prints nothing
```

The class's own `__new__` wrapper, which clones the prototype and calls `__init__`, is the
one that runs.

## Proposed fix

Call the user's `__new__` with the class and the arguments, and `__init__` on its result when
that is an instance of the class. `super().__new__(cls)` is `__pyc_new_instance__(cls)`. Until
then, refuse the definition.

## Verification

The program above, a `__new__` that returns a cached instance, and one that counts through
`cls.created += 1`, on both backends.
