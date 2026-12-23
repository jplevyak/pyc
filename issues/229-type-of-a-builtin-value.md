# 229 — `type(3) is int` answers False

**Status:** open, filed 2026-12-23, found while fixing
[228](closed/228-return-notimplemented.md).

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

## Direction

`type(x)` is the `typeof` primitive (issues/219), answered with a class
object. The scalar builtins have none (`cg_class_name_plan`: "a builtin class
has no class object yet"), and `int` the name is an alias of `int64`. Give
them one, or decide `type(x) is C` from the types, as `isinstance` is.
