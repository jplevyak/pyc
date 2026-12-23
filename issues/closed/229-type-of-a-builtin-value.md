# 229 — `type(3) is int` answers False

**Status:** closed 2026-12-23, filed the same day, found while fixing
[228](228-return-notimplemented.md).

## Symptom

```python
print(type(3) is int, type(2.5) is float, type("a") == str)
print(type(3).__name__)
```

The first line compiles without a warning and prints `False False False`;
CPython prints `True True True`. The second is refused ("illegal primitive
argument type expression illegal: int64"), and `int.__name__` prints `int64`.
`type([1]) is list`, and `type` of any class instance, are right.

The first line is a silent wrong answer, also under `--strict`.

## Cause and fix

- `typeof` read the `meta_type` of the value's sym. A constant's own is
  itself, so `type(3)` was the value `3`. It now reads the constant's type's
  (`fa_prims.cc`).
- `is` between two operands that can each be only one and the same class is
  True. A class value is a single object.
- A builtin class has no class object; its value is an odd integer per class.
  The C backend left the numeric classes out, printing a C type name, and the
  LLVM backend had none of it: every builtin class was null, so
  `[int, str][1] is int` was True. Both now ask `cg_builtin_class_id`.
- `==` and `!=` on class values are identity (`__pyc_class_type__`).
- `IFACallbacks::class_display_name` gives the language's name for a class:
  `int`, not `int64`, for `__name__` and `print(type(3))`.

## Still refused

- `type(x)` where x may be None or an instance: None has no class object.
- `t.__name__` where t may be several builtin classes.
- `print(A)`, `repr(A)` and `{A: 1}` with a user class.
- `type(x)(...)`, a call of a builtin class held in a value.

## Verification

`tests/type_of_builtin_value.py`, `tests/builtin_class_values.py`, both
backends; the same programs under `--strict`.
