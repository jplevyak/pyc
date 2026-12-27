# 221 — subclasses of `int`, `str` and `dict` that carry attributes

**Status:** open. The `dict` half landed 2026-12-06; `int` and `str` remain.

Rows 3 (`dict`) and 6 (`int`, `str`) of [the issue index](README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
([217](217-which-library-gaps-are-necessarily-dynamic.md) fix 3). Only the
`dict` half serves compiling shedskin ([196](196-compiling-shedskin-with-pyc.md)):
shedskin's source (7aef6e02) has no `enum` import and no subclass of `int`
or `str`, and its `re` flags are plain ints in `pyc_lib/re.py`. The `int`
and `str` half serves the library set only, so it comes after shedskin's
imports and `ast`. These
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

### Measured 2026-12-06

- `class P(int)` with nothing else compiles. `P(3)` goes through int's
  constructor (`build_syms`' `is_int_ctor` `__new__`) and returns a
  plain `int64`. `P(3) + 1` and `isinstance(p, int)` then work by
  accident, and `type(p).__name__` prints `P`, folded from the static
  call. Any method of P is `unresolved member 'double' of class 'int64'`.
- `class S(str)`: `S("hi")` has no type.
- `bool` is not a model to copy. pyc refuses `True + 1` ("illegal primitive
  argument type ... bool"). `bool` is in the is-instance relation of
  `int64` (`implements`, ifa/081, issues/214), but not in the numeric
  lattice that the primitives accept.

Since 2026-12-26 ([269](closed/269-builtin-classes-as-function-values.md)) a subclass of `str` or
`bytes` without an `__init__` is refused by name, and so is a special method in a subclass of `int`
or `float`, which was silently ignored. `type(P(3)).__name__` can still print `int`.

### Design: a scalar subclass is a numeric (or string) type with its own identity

Enum members must stay what they are. An `IntEnum` member has to be an
`int` (`m + 1`, `m == 1`, a list index, `d[m]` meeting `d[1]`,
`isinstance(m, int)`), and still keep `type(m)`, `repr(m)` and `m.name`.
Lowering members to plain ints would lose the last three silently. A record
that wraps the int fails differently: every int primitive rejects it, and
`int.__add__(1, p)` cannot unwrap its `other`.

So, as for a tuple in 220, an instance has the builtin's representation and
the class's identity:

1. **The class sym.** For a class whose MRO reaches `int` or `float`, the
   frontend gives P the base's `num_kind` and `num_index`. It is a
   `specializes` child of the base, so int's methods dispatch to it and
   P's own methods override them. It is also in the base's `implements`,
   so `isinstance(p, int)` holds, and it is a member of `anynum`, so the
   primitives accept it. C type and size: the base's.
2. **Results are the base's.** `coerce_num` and `type_num_fold` answer
   from `sym->type`. A value of P has type P, so a fold on P must coerce
   as its base: `P(3) + 1` is an `int` in CPython. The rule is that
   coercion first maps a scalar subclass to the base it represents.
3. **Construction.** `P(x)` is the base constructor followed by a
   representation-preserving retag to P: a `coerce` to P, which emits as
   a no-op cast because P's C type is the base's.
4. **Identity.** `type(p) is P` and P's `repr` are static while the value
   is only ever a P. A `{int, P}` merge, in a list of members mixed with
   ints say, has one representation (`int64`) and loses the class. Like
   220's merged tuple, it is refused, not tagged, until a program needs it.
5. **No instance attributes.** CPython gives `P(3)` a `__dict__`. Here a
   write `self.x = ...` in an int/str subclass is refused, as unboxed.
   `IntEnum` does not need one: a member's `name` is a function of its
   value within its class, which the enum lowering already builds.
6. **`str` the same way**, with `sym_string`'s representation. Its methods
   return plain `str`, as CPython's do.

`bool` falls out of 1-2 if pyc's `bool` is made such a subclass of `int`.
That is a separate decision with its own corpus risk, so it is not part of
this change.

Steps, each verified against CPython on both backends and `--strict`:

1. P(int) and P(float): steps 1-3 for numbers, with tests for methods,
   arithmetic to `int`, comparison, `isinstance`, and use as a list index
   and as a dict key.
2. P(str).
3. `IntEnum` and `StrEnum` in `pyc_lib/enum.py` and the enum lowering
   ([208](208-enum.md)).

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
