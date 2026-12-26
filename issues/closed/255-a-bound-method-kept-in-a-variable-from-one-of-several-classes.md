# 255 — a bound method kept in a variable is refused when its receiver has several classes

**Status:** closed 2026-12-25. Found the same day. One of the faults found beside it was a
**silent wrong answer**.

## Symptom

`for o in [A(), B()]: m = o.g; print(m(1), m(2))` was refused (ifa/102), as was passing `o.g` to
a function, or keeping it in a list or a field. With one call of `m` it worked, because the
inliner then combines the read and the call into a method call.

## Fix

A bound method is a closure of the method's name and the object. Where the object's class
decides the method, `split_bound_method_calls` (since issues/260 part of `split_callees`, `ifa/optimize/inline.cc`) loads the object from
the closure and turns the call into the method send `[g, o, args]`, which both backends already
dispatch. `mark_live_avars` keeps the object in the closure, and the method slots, live. This
also closes [ifa/220](../../ifa/issues/closed/220-codegen-calling-a-none-or-bound-method-union-has-no-arm.md)
(None or a bound method).

## Found beside it

- **`cb is None` was true of a method.** With `cb = o.g if c else None` and `cb` never called, the
  analysis dropped the closure as unused, which left only None: `is None`, `is not None` and
  `if cb:` all answered for None. A closure is now kept where it meets None. LLVM refused the
  program.
- **The compiler crashed** when such a value was passed to a constructor (`inline_single_pnode`
  read a type that was not there).

## Refused, and filed

- One variable that holds different methods, or a method and a plain function:
  [260](260-one-variable-holding-different-methods.md).
- A static or class method read through objects of several classes:
  [261](../261-a-static-method-through-objects-of-several-classes.md).

## Verification

`tests/bound_method_*.py` and `tests/getattr_default_bound_method_union.py`, on both backends and
under `--strict`.
