# 263 — `hasattr(o, "x")` is False when `x` is a property

**Status:** closed 2026-12-26. Found 2026-12-26 while fixing
[262](262-an-attribute-of-none-is-not-a-catchable-error.md). A silent wrong answer.

## Symptom

```python
class A:
    def __init__(self): self._x = 1
    @property
    def x(self): return self._x
print(hasattr(A(), "x"))   # CPython: True.  pyc: False
```

Both backends. A property is read through `__pyc_get_x__`, and the `has_attr` primitive looks
for a field or method named `x`. `getattr(o, "x", default)` asks the same question, so it
returns the default.

## Fix

- Every class has the accessors `__pyc_get_x__` once some class has a property `x`, so they do not
  say which class has it. A class that defines the property now has the marker method
  `__pyc_prop_x__` too, and `has_attr` asks for it through `IFACallbacks::has_computed_member`.
- `hasattr(o, "x")` and `getattr(o, "x", d)` run the getter, as CPython does. An AttributeError
  from it means no; any other exception goes on (`emit_attr_test`). `hasattr` as a condition
  branches directly, so `o` is narrowed in both arms, also under `not` and `and`.
- A function that calls `hasattr` or `getattr` on a property can raise, and so can one that calls
  `getattr(o, "v")` with `o` None. The caller did not check, and the exception ended the program.
- In the generated code, `hasattr(o, "m")` for a method asked the class's clone, which has no
  methods, and could answer False where `o` holds one of several classes. It asks the class.

`hasattr` of a variable that holds one of several classes themselves is still refused when their
answers differ, as before.

## Verification

`tests/hasattr_*` and `tests/getattr_none_in_function` match CPython on both backends and under
`--strict`.
