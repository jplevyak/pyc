# 270 — several builtin classes in one variable

**Status:** closed 2026-12-27. Found 2026-12-26 with [269](269-builtin-classes-as-function-values.md).
A refusal; one part was a **silent wrong answer**.

## Symptom

```python
for f in (int, float): print(f("2"))
for f in [str, repr]: print(f(2))
```

`codegen: the dispatch of '__coerce__' has no arm for receiver type(s) int64, float64: no tag
compare, None test or direct call`. The same with two user classes works
([258](258-calling-a-class-taken-from-a-list.md)).

## Cause

A user class value is a pointer to its class object, which a call's arms compare. A builtin class
has no class object: its value is an odd integer (`cg_builtin_class_id`), and no arm was made
for it.

## Fix

`cg_class_arm_of` gives the class an arm tests for, user class or builtin, and both backends compare
with the class object's address or the builtin's integer. Functions, user classes, None and builtin
classes can be in one variable.

Three gaps beside it:

- **Silent:** a builtin class assigned where None also can be was None. `def pick(n):` returning `int`
  or `None` gave `pick(0) is None` True, on C; `f = int` over a module-level `f = None`, on LLVM. Both
  backends dropped the copy, for LLVM a user class's too.
- A function with default arguments beside a class (`for f in (sorted, list)`) was refused: the call
  goes through a wrapper, whose address is not the value's.
- With several clones of a function, the arm compared the clone's address. It is the function's
  one value now (`cg_value_fun`), and two versions one value cannot tell apart are refused.

## Not covered

- `for f in (int, float): print(f("2"))` prints `2.0` for `int`: the result is one variable that
  holds both, which `--strict` refuses and the default mode widens with a warning (issues/171).
- Results that have no common representation (`str` and `int`) are refused.
- `t.__name__` with `t` one of several builtin classes is refused.

## Verification

`tests/builtin_classes_in_one_variable.py`, `builtin_class_or_none.py`,
`builtin_class_in_optional_places.py` and
`functions_with_defaults_beside_classes.py` match CPython on both backends.
