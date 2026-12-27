# 269 — `str`, `bool` and the container classes cannot be used as function values

**Status:** open. Found 2026-12-26 while fixing
[267](closed/267-an-exception-raised-in-str-is-lost.md). A refusal of very common Python; for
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

## Verification

The program above, and the same for each class found, match CPython on both backends.
