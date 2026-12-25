# 242 — a subclass of `list`, `set` or `tuple`

**Status:** open. `dict`, `set` and `frozenset` done 2026-12-24 (below). A subclass of
`list` or `tuple` is refused with a message, which ends the crash and the wrong output;
supporting them is the rest. Found 2026-12-23 writing `pprint`. `int` and `str` are
[221](221-subclasses-of-int-str-and-dict.md).

What pyc did when this was filed:

| program | CPython | pyc |
| --- | --- | --- |
| `class L(list): pass`; `a = L(); a.append(1); print(a)` | `[1]` | **pyc segfaults** |
| `print(L())` | `[]` | `[<instance>]`, **silent** |
| `L([1, 2])` | a list | compile error |
| `class S(set): pass`, one element, printed | `S({1})` | `{1}`, **silent** |
| `class T(tuple): pass`; `T((1, 2))` | a tuple | compile error |

The segfault is in the analysis: `structural_assignment` calls `get_element_avar`
on the CreationSet of `L`, which has no element variable
(`ifa/analysis/fa.cc`, from `add_prim_send_constraints`).

**Fix.** An instance of a class deriving from `list` needs list's layout and
element, as `dict`'s subclasses keep dict's fields; `tuple`'s have a precedent in
`namedtuple` ([220](closed/220-a-tuple-that-carries-its-class.md)). Until then,
refuse the class statement: that ends the crash and both wrong answers.

## Investigation, 2026-12-24 (before the fix)

Eight small programs with such subclasses, none of which compiles. `dict` is not done
either: only a subclass that keeps `dict`'s constructor, called with no arguments, or
one whose `__init__` calls `dict.__init__(self)`.

- **`dict` and `set`** are library classes, so a subclass is an ordinary one. What
  fails is construction. (1) `D({"q": 2})`, `D(z=3)`, `S([1, 2])`: the arguments are
  handled where the call names `dict` or `set` itself, so a subclass has no such
  constructor. (2) A subclass `__init__` that does not call the base's leaves `_items`,
  `_mask` unset; CPython's storage comes from `__new__`. (3) `super().__init__(xs)`:
  same cause as (1). And `S({1})` prints without the class name: `set.__str__`.
- **`list`** is a primitive type, a bare `_CG_list`, with no class tag and nowhere for a
  field. Giving a subclass that layout loses both. A library class that HOLDS a list and
  forwards list's methods works today when it does not derive from `list`: iteration,
  slices, `sorted`, `sum`, `max`, `list(x)`, `+`, `==`, `in`, user methods. Deriving it
  from `list` too fails in clone ("mismatched field sizes: class 'closure'"). So: the
  base name `list` in a class statement becomes that library class, and
  `isinstance(x, list)`, `[1] + x`, `ys.extend(x)`, `ys == x` and an unbound
  `list.append(self, v)` have to be taught it. Not tried: those five.
- **`tuple`**: a `NamedTuple` is already a tuple subclass, with its layout and class tag,
  so the representation exists. Missing: `T((1, 2))` and `tuple.__new__(cls, (a, b))`, a
  tuple made with the subclass as its kind.

Used by: no corpus program subclasses `list`, `set` or `tuple`; shedskin itself
subclasses only `dict`.

## `dict`, `set` and `frozenset`, 2026-12-24

`inject_container_bases` (`python_ifa_main.cc`) adds to the builtin classes, only in a
program that subclasses them and needs it:

- **Storage from `__new__`.** The builtin `__init__` is renamed `__pyc_storage__`, and
  the constructor wrapper calls it before any `__init__`, so a subclass's own need not
  call the base's.
- **`__init__(self, xs)`**, which `D(xs)`, `S(xs)` and `super().__init__(xs)` reach. It
  fills a plain container and takes its storage, so a subclass's `__setitem__` or `add`
  is not called, as in CPython. One that takes keywords is added only when the program
  passes some.
- **Text with the class's name**, `S({1})`, `F()`.

Also fixed, neither about subclasses only:

- `dict(z=3)` and `dict(xs, z=3)` **silently dropped the keywords**.
- `class D(Mixin, dict)`: `object` came before `dict` in the linearization, so its
  `__str__`, `__eq__` and `__init__` won. It now comes last (`merge`, `ifa/if1/ast.cc`).

Limits: `super().__init__(**kw)` into `dict` is refused (issues/189's rule); a base
named through an alias (`B = set; class S(B)`) is refused, as before.

Tests: `dict_set_subclass_init`, `dict_keyword_arguments`, `list_subclass_refused`,
`tuple_subclass_refused`.
