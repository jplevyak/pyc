# 230 — `5 == obj` does not ask the object

**Status:** closed 2026-12-23, filed the same day, found while fixing
[228](228-return-notimplemented.md).

## Symptom

```python
class P:
    def __init__(self, x):
        self.x = x
    def __eq__(self, o):
        return self.x == o

print(5 == P(5), "a" == P("a"), 5 != P(5))
```

CPython prints `True True False`; pyc prints `False False True`, with no
warning, also under `--strict`. `P(5) == 5` is right, and all of it is right
in a program that mentions `NotImplemented`.

`5 < P(5)` and `"s" + P(5)` are refused at compile time rather than wrong.

## Cause

`int.__eq__` and its like answer False for any operand that is not a number
(`__pyc__/02_numeric.py`). CPython's return NotImplemented, and the operator
goes on to `P.__eq__`.

## Fix

`builtin_operators_defer` (`python_ifa_main.cc`) now also serves a program
that does not mention NotImplemented. There nothing can decline, so a
builtin's operator given an instance of a user class returns the instance's
reflected method's result. It is added only for the operators some class in
the program defines the reflected method of, so other programs are unchanged.
This also makes `"s" + v`, `[1] + v` and the like work where `v` has
`__radd__`; they were refused.

The orderings (`5 < P(5)`) stay refused. `object.__gt__` calls `__lt__` back,
so for a class with neither the two would call each other for ever.

The REPL builds the builtin module once, before any input, so an input with
such a class takes the whole-program path, as one with a property does.

## Verification

`tests/builtin_operand_reflects.py`, `tests/builtin_operand_library_types.py`,
both backends; the same programs under `--strict`.
