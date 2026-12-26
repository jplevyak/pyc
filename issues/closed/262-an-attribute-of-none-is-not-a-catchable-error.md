# 262 — reading an attribute of a variable that holds None stops the program

**Status:** closed 2026-12-26. Found 2026-12-26 while fixing
[261](261-a-static-method-through-objects-of-several-classes.md).

## Symptom

```python
class A:
    def g(self, x): return x + 2
class B:
    def g(self, x): return x + 3
def pick(i):
    if i == 0: return A()
    if i == 1: return B()
    return None
for i in range(3):
    try: print(pick(i).g(i))
    except AttributeError: print("AE")
```

CPython prints `AE` for the third. pyc prints
`Unhandled exception: 'NoneType' object has no attribute 'g'` and exits, on both backends. The
message is right; the `except` is not reached.

Writing one was worse: `o.v = 3` with `o` None was a segmentation fault on the C backend and
an endless loop on LLVM.

## Fix

In a program that has an `except`, a `finally` or a `with`, each attribute step of user code
starts with the test CPython makes (`emit_none_attribute_check`):

```python
if o is None: raise AttributeError("'NoneType' object has no attribute 'g'")
```

It comes before a call's arguments are evaluated, and covers reads, calls, stores, augmented
assignment, properties and `getattr(o, "g")`. It folds away where the analysis finds that `o`
cannot be None. The method's own `self`, modules and classes by name have none
(`pyc_none_checked_attribute`). Compile time over the 15 corpus programs that catch something:
0 to 13% more.

Not covered: `len(None)`, `None[0]`, iterating None and operators on None still end the program
([ifa/165](../../ifa/issues/165-none-reaching-an-operation-is-silently-accepted.md)). So does an attribute of
None in library code.

A program that catches nothing has no such test: both backends check the receiver
(`nil_period_receiver`), and end the program with CPython's message. That check now covers
stores, which were silently ignored or crashed.

## Verification

`tests/none_*_caught`, `tests/none_receiver_several_classes`, `tests/none_field_always`,
`tests/none_attribute_order_and_finally` and `tests/none_property_and_getattr` match CPython on
both backends and under `--strict`.
