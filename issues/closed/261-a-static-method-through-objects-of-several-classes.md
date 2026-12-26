# 261 — a static or class method called on objects of several classes is refused

**Status:** closed 2026-12-26. Split 2026-12-25 from
[255](255-a-bound-method-kept-in-a-variable-from-one-of-several-classes.md). Mostly
refused; two shapes were silent wrong answers (below).

## Symptom

For `for o in [A(), B()]: print(o.g(1))`:

| `A.g` | `B.g` | result |
|---|---|---|
| static | static | refused: "'B' is blind-cast to 'A'", a slot elided in one class only |
| static | ordinary | refused by the analysis |
| class method | class method | refused: illegal primitive argument type `cls` |

Found while fixing it:

- Class methods of two unrelated classes: `print(o.g(1))` called the first class's method for
  both objects, silently.
- A class method called on an instance of a class with a subclass was refused.
- `super().s(x)` in a class method called the class's own override of a static method `s`,
  silently, and `super().h(x)` of another class method was refused.
- A class value (`g = lambda self, x: ...`) in one class and methods with default arguments in
  others were refused.

## Fix

- **A class method** has a second function for instances, dispatched on the instance's class as
  an ordinary method is: `def g(self, ...): return <the class method>(self.__class__, ...)`
  (`build_instance_forwarder`). The class's member stays the method itself, for `C.g`. The
  analysis knows the function by `Fun::forwards`.
- **A static method** is a plain function, so it is one of the class's values
  ([250](250-a-computed-class-attribute-does-not-override-a-method.md), `Sym::value_attrs`): its receiver takes no part in the dispatch on
  the selector. `split_static_reads` (`ifa/optimize/inline.cc`) writes the read as
  `if o is a C: t = C.g elif ... else: t = o.g`, so no slot is read and `a.g is A.g` holds.
- **`super()` in a class method** dispatches as the parent's meta type, the type of a class
  value.
- **A wrapper that fills in defaults** counts as the method it wraps
  (`poly_dispatch_classtag_targets`).

## Verification

Each row of the table, and each shape above, matches CPython on both backends and under
`--strict`: `tests/static_method_*`, `tests/class_method_*`, `tests/method_kinds_defaults`,
`tests/super_static_in_class_method`, `tests/class_value_or_method_defaults`.
