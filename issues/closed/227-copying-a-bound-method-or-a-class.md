# 227: `copy` of a bound method or a class did not compile

**Fixed 2026-12-22.** Test: `tests/copy_bound_method.py`.

Found while fixing the copy of a plain function
([226](../226-a-constants-value-over-the-whole-ast-walk.md)). Every shape was
refused, none was wrong at run time.

## Symptom

- `copy.copy(a.m)`, `copy.deepcopy(a.m)`: the C compiler refused
  `'_CG_ps...' from incompatible type '_CG_void'`.
- `copy.deepcopy(A)`, `A` a class: `'k' has no type`. (`copy.copy(A)`
  already worked.)

## Cause and fix

The library now says what a copy is for each of these types
(`__pyc__/00_runtime.py`: `__pyc_class_type__`, `__pyc_function_type__`,
`__pyc_closure_type__`, named for ifa's `anytype`, `function` and `closure`).

- **Class.** `obj.__deepcopy__()` on a class value found the method its
  instances use. A method on the classes' own type answers first. That could
  not share the public name: `cls.__deepcopy__(x)` must still mean the user's
  method, and the first version of this fix refused it. The hook is
  `__pyc_deepcopy__`, private as `__pyc_copy__` is, and a class that defines
  `__deepcopy__` gets a hook that calls it. An object no longer has a
  `__deepcopy__` its class did not define, as in CPython.
- **Bound method.** Its copy is itself. Its deepcopy is the same function with
  a deepcopy of the receiver, CPython's `_deepcopy_method`, built with `make`
  from its parts. Cloning the closure and then storing the receiver was tried:
  it leaves the original receiver's type in the new closure (110 found the
  same for tuples).
- **A closure that is only copied** was dropped from the types, because only a
  call marked it used. Reading its parts marks it too.
- **C backend, a false refusal.** The check for a number passed to an untyped
  parameter compared parameters with the call's visible arguments, though a
  closure supplies the first ones: `self` was compared with `1`.

Gained on the way: a user `__deepcopy__` reached through a field, a list or a
tuple failed to compile, and now matches CPython.

## Not covered

- A `__deepcopy__` whose `memo` has no default: pyc has no memo table.
- `x is int` with `x` a variable holding a builtin class does not compile on
  the C backend (LLVM accepts it). It needs no copy to show, and is not filed.

## Measured

Suite 688/0 on both backends, and every other `make test` gate passes. Corpus
`check__default__c9de1650+4961c91a` against `d6a1895b+e5f76047`: every verdict,
warning count and output the same on 77 programs; ess -1 of 37035, css -3 of 158674, container_cs +0 of 3062.
