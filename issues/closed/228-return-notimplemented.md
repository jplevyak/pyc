# 228 — `return NotImplemented` does not compile

**Status:** closed 2026-12-23. Filed the same day from
[207](../207-core-library-batch.md) (datetime).

## Symptom

```python
class V:
    def __add__(self, o):
        if isinstance(o, V):
            return V()
        return NotImplemented
```

When the last line was reachable for some caller, pyc refused it: "illegal
primitive argument type expression illegal: unknown_type". One shape reached
the C compiler and failed with `unknown type name '_CG_unknown_type'`. It is
the documented way to write an operator, so ordinary classes use it.

## Fix

`NotImplemented` is now a value, the only instance of a class in the builtin
module, and each operator does what CPython's does: call the left operand's
method; if it returned NotImplemented, call the right operand's reflected one;
if that did too, raise TypeError, or compare by identity for `==` and `!=`.
`a += b` runs `__iadd__`, then all of `a + b`.

- `emit_operator` (`python_ifa_build_if1.cc`) emits the calls and an
  `isinstance` test after each. The analysis folds the test wherever a method's
  result is known, contour by contour, so most sites keep one call.
- `inject_notimplemented` (`python_ifa_main.cc`) gives every type a hook
  `__pyc_r_<op>__` that returns NotImplemented, and a class that defines the
  reflected method one that calls it. The hook holds CPython's rule that
  arithmetic does not ask two operands of the same type twice.
- `builtin_operators_defer` makes a builtin's operator return NotImplemented
  for an instance of a user class: `"s" + v`, `1 - v`, `3 == v`. ([230](230-number-equals-an-object.md)
  does the same for a program without NotImplemented.)
- `x is NotImplemented` narrows `x`, as `x is None` does.

All of it is only in a program that mentions the name, so other programs
compile as before.

The first direction written here, lowering `return NotImplemented` to a call of
the reflected method, was wrong: `def __radd__(self, o): return
self.__add__(o)` is common, and the two would call each other for ever.

Found on the way: `x ** y` had no exception check after it, so an exception
raised by `__pow__` was lost until the next check.

## What is not modelled

- A right operand whose type is a subclass of the left's is not asked first.
- `None + v` is refused at compile time even when `v` has `__radd__`.
- A method that returns a number for some values and NotImplemented for others
  of the same type is refused: the two have no common representation.
- `pyc_lib/datetime.py`'s classes still raise the TypeError themselves, and
  answer False to `==` with a foreign type without asking it.

## Verification

`tests/notimplemented_*.py`, on both backends; the same programs under
`--strict`.
