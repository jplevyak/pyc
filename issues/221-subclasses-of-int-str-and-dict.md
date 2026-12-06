# 221 — subclasses of `int`, `str` and `dict` that carry attributes

**Status:** open. The `dict` half landed 2026-12-06; `int` and `str` remain.

Row 3 of [the issue index](README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
([217](217-which-library-gaps-are-necessarily-dynamic.md) fix 3). These
library classes need a subclass of a builtin:

- `Counter`, `OrderedDict` and `defaultdict` need `dict`;
- `IntEnum` needs `int` ([208](208-enum.md));
- `StrEnum` needs `str`.

## `dict`: most of it already worked

The first probe was a user `class C(dict)` with its own methods, attributes,
a `__setitem__` reaching dict's through `super()`, and `update`, `sorted`,
`pop` and `isinstance`. It matched CPython, so a subclass of dict is a
record whose class specializes dict, as any user subclass is. What was
missing:

1. **`__missing__` was never called.** `dict.__getitem__` raised `KeyError`
   unconditionally. It now returns `self.__missing__(key)`, and `dict`
   defines a `__missing__` that raises. CPython's dict has no `__missing__`
   and checks for the subclass's at run time. Dispatch on the receiver's
   class gives the same answer statically.
2. **`print` of a subclass ignored its `__repr__`.** `dict.__str__` held the
   body, and `__repr__` called it. They are swapped, as tuple's were in
   [220](closed/220-a-tuple-that-carries-its-class.md): `__str__` returns
   `self.__repr__()`, like CPython's `object.__str__`.
3. **A builtin class used as a value was printed as its bare name in C**
   (`x = list; x is list`, or `list` folded into a call). The name is
   undeclared in C, so the C backend failed to compile. LLVM was right.
   `cg_builtin_class_value` (cg.cc) gives each builtin class an odd integer
   as its value. It is never null, since a class is truthy, never an
   object's address, and needs no declaration. It is used for a global Var
   naming the class and for an `is` operand.
   `defaultdict(list)`'s `if not self.default_factory` reached this once
   defaultdict was a dict.

`pyc_lib/collections.py`:

- `Counter`, `OrderedDict` and `defaultdict` are now `class X(dict)`. They
  wrapped a dict in a field `d`, so `isinstance(c, dict)` was False.
- `Counter`'s zero for a missing key is `__missing__`.
- `defaultdict`'s factory call is `__missing__`, and `default_factory` is an
  attribute, as in CPython.
- Each keeps only the methods dict does not already have.

Tests, all byte-identical with CPython on both backends:

- `tests/dict_subclass`: covers `__missing__`, a `__setitem__` override
  through `super()`, an attribute, `__repr__` through `print`, `str`, `repr`
  and a list, a plain dict's `KeyError`, and a builtin class value.
- `tests/collections_dict_subclasses`: covers the three classes and
  `isinstance(..., dict)`.

### Found on the way, not fixed here

- **A diagnostic took minutes.** `extract_contour_user_loc` (fa.cc) walked
  up the callers with no visited set, a cost of (callers)^10 when one
  contour is reachable by several paths. A small program combining a
  `dict` subclass, a read that only raises, and `sorted`/`pop` on another
  subclass ran past 100 s inside `show_violations`. It now visits each
  contour once and returns in a second. This one is fixed.
- **A dict whose values are never written reads as its key type.**
  Example:

  ```python
  class Cnt(dict):
      pass
  c = Cnt()
  c["a"] += 1   # CPython: KeyError
  ```

  Together with a second dict subclass, pyc reports `illegal primitive
  argument type ... str` at the `+=`. The value read only raises, so it
  has no type. The likely cause is the start-merged list CreationSet:
  `c._vals` is never written and shares its contour with a `_keys` list
  of strings. The plain-dict version compiles. Only a program that always
  raises `KeyError` reaches it. The full repro, which also hung in the
  diagnostic above before that fix:

  ```python
  class Cnt(dict):
      pass

  class Logged(dict):
      def __init__(self, tag):
          super().__init__()

      def __setitem__(self, k, v):
          super().__setitem__(k, v)

  c = Cnt()
  c["a"] += 1
  l = Logged("t")
  l["y"] = 2
  print(list(l.items()))
  m = {"k": 1}
  m.update(l)
  print(m, sorted(l), l.pop("x"), l)
  ```
- **Builtin class names.** `int.__name__` is `int64` and
  `float.__name__` is `float64`; `print(int)` prints `<instance>`;
  `type(3).__name__` is refused. `int` is an alias of the internal `int64`,
  and the class value takes the unaliased name.
- **Dict views print as `<instance>`.** `print(d.keys())` does this for a
  plain dict too.
- **`print(d.get(k))` with no default is refused under `--strict`** for a
  plain dict too. The value is `None | V`, with no representation.

## `int` and `str`: what remains

`class P(int)` compiles `P(3)` to a plain `int`, and `P(3).f()` is
unresolved. The approach is 220's: an instance is the builtin's layout
(an `int64`, a string) whose static type is the class. Methods dispatch
statically, and a run-time class tag is needed only for a value-dependent
`{int, P}` merge. `IntEnum` and `StrEnum` are the consumers ([208](208-enum.md)).

## Verification

`dict` half, 2026-12-06:

- `make test` passes: 646 tests on both backends, 0 failed, and all 18
  IR phases. A first run had 13 failures, all compile failures from one
  cause: the builtin-class-value helper also renamed `int64`, and a numeric
  type's bare name is also its C typedef, used by `_CG_prim_coerce` as a
  type. Numeric types are now excluded.
- Corpus sweep `check__default__fe901312+cc0b2014`, against step 4's
  `check__default__b14a36f1+123b1ab0`: compile_fail 0, run_fail 0, and
  stdout differs for othello2 only, as before. CreationSets went from 3069
  to 3071: `life` −1, and `othello3`, `plcfrs` and `sudoku4` +1 each. The
  three programs that use `defaultdict` (`life`, `mastermind2`, `othello3`)
  give the same verdicts.
