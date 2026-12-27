# 269 — `str`, `bool` and the container classes cannot be used as function values

**Status:** closed 2026-12-26. Found 2026-12-26 while fixing
[267](267-an-exception-raised-in-str-is-lost.md). A refusal of very common Python; for
`bool`, a silent wrong answer.

## Symptom

```python
print(list(map(str, [1, 2])))        # illegal call argument type 'f' illegal: str
print(sorted([3, 20, 1], key=str))   # expression has no type
f = str
print(f(3))                          # illegal call argument type
```

`map(repr, ...)` works: `repr` is a function. `str(x)` by name is rewritten to `x.__str__()`, and
nothing serves a call of the class through a value.

## The other builtin classes

`list(map(C, xs))` with a fitting `xs`, on 2026-12-26:

| `C` | |
| --- | --- |
| `int`, `float` | right |
| `str`, `list`, `tuple`, `set`, `dict`, `bytes` | refused |
| `bool` | **wrong, silently**: `map(bool, ["1", ""])` does not give `[True, False]` |

## Fix

`str`, `bytes`, `list`, `tuple`, `set` and `dict` have a class-level `__call__`
(`@__pyc_metamethod__`, as `enum` has) that makes the call by name. In a builtin class it is one
more signature beside the constructor, not a replacement, so `defaultdict(list)` and a subclass of
`dict` with its own `__init__` keep theirs. `str()` through a value gives `""`. The one-argument
call of `bool` asks for truthiness instead of doing a C cast.

A subclass inherits the call, and for `str` and `bytes` it would make a plain `str`: such a class
without an `__init__` is refused by name ([221](../221-subclasses-of-int-str-and-dict.md)). It was
refused before too, as "has no type". A special method in a subclass of `int` or `float` was
silently ignored, and is refused now.

## Not covered

- Several builtin classes in one variable, `for f in (int, float)`:
  [270](../270-several-builtin-classes-in-one-variable.md).
- `map(bytearray, xs)`: refused; the constructor takes only a length.
- `int(x, base)` and `str(b, encoding)` through a value: refused.

## Verification

`tests/builtin_class_*` match CPython on both backends and under `--strict`;
`tests/str_subclass_refused` and `tests/int_subclass_method_refused` hold the refusals.
