# 220 — a tuple that carries its class: `typing.NamedTuple`, `collections.namedtuple`

**Status:** closed 2026-12-06. Every step landed (2026-12-05/06):
`typing.NamedTuple` and `collections.namedtuple` compile and match CPython,
and so does shedskin's `VarLookup`. What stays refused, and why, is in the
step sections: the run-time class tag for a value-dependent `{tuple,
NamedTuple}` merge (step 2), and `_replace`, `_asdict`, `_make`, computed
field lists and the subclass idiom's `__new__` (steps 3 and 4). Filed 2026-12-05 as step 2 of the "Next steps" table in
[the issue index](../README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
([196](../196-compiling-shedskin-with-pyc.md) item 4,
[217](../217-which-library-gaps-are-necessarily-dynamic.md) fix 2).

## Symptom

```python
from typing import NamedTuple
class VarLookup(NamedTuple):       # shedskin python.py:560
    var: int
    is_global: bool
```

fails with "base 'NamedTuple' of class 'VarLookup' is not a class", and
`from collections import namedtuple` with "cannot import name". Both are
refused, not miscompiled: `pyc_lib/typing.py` leaves `NamedTuple` out on
purpose.

## Why not a class with fields

[196](../196-compiling-shedskin-with-pyc.md) item 4 notes that the
frozen-dataclass lowering of [195](../195-typing-and-dataclasses.md)
serves shedskin's one use exactly. It is not CPython's object, though: a
NamedTuple IS a tuple. Indexing, unpacking, `len`, iteration, `*p`, `"%d %d"
% p`, `==` and `hash` agreeing with the plain tuple, ordering, and
`isinstance(p, tuple)` all hold in CPython. A class with fields gets each of
those wrong or refused one by one, and two of them (`hash`, `isinstance`)
compile silently unless refused explicitly. A tuple whose type is a
subclass of `tuple` gets all of them from the tuple machinery that exists.

## Design

**The instance is a tuple CreationSet whose sym is the class.** The class
sym specializes `tuple`, so it joins `sym_tuple->specializers`, and every
tuple method in `__pyc__/04_sequence.py` and the unrolled ones
`inject_tuple_methods` generates dispatches to it unchanged. The class's own
methods (the field properties, `__repr__`, `_replace`, user methods) are
found first. Layout is the tuple's: a fixed-arity record, per-position
element types, nothing per field name.

**What is not by name.** A field is CPython's own descriptor: `p.var` is
`tuple.__getitem__(p, 0)` through a property the class defines, generated as
`@property def var(self): return self[0]`. The index is a constant, so the
read is the position's own type, as `t[0]` on a plain tuple is.

Steps, each landed and measured on its own:

1. **IFA: a tuple of a subclass sym.** Construction is `make` with the
   class sym in place of `sym_tuple`. The twelve sites that test a tuple by
   `cs->sym == sym_tuple` (fa.cc 600, 1917, 4547, 6001, 6025, 9235;
   clone.cc 1650, 1687, 1696; codegen_common.cc 248, 1743; fa_debug.cc)
   ask instead whether the sym is a tuple sym. Those that already ask
   `sym_tuple->specializers` need nothing. Stop condition, written before
   building: if a tuple CS of a subclass sym needs a different layout from
   a plain one anywhere in codegen, the CS's sym cannot be the class, and
   the class moves to a separate field on the CS.
2. **The class tag.** `type(p)`, `p.__class__`, `isinstance(p, VarLookup)`
   and a dispatch over `{VarLookup, tuple}` all need the class at run time.
   A record tuple has no header today: find out whether it needs one, or
   whether every such union is split by demand first (a dispatch that cannot
   resolve statically is a demand).
3. **`typing.NamedTuple` lowering** (python_ifa_dataclass.cc, beside
   `@dataclass`): `class X(NamedTuple)` with annotated fields and defaults
   becomes `class X(tuple)` with a constructor taking the fields (positional
   or keyword, with defaults), a property per field, `__repr__` in CPython's
   form `X(a=1, b=2)`, `_fields`, `_replace`, and `_asdict` (refused unless
   the fields share a type). User methods stay. A subclass of X follows
   CPython's rules for it.
4. **`collections.namedtuple("P", fields)`** at module level, with constant
   arguments (`["x", "y"]`, `"x y"`, `"x, y"`; `defaults=`, `rename=`),
   lowered to the same class. A computed field list is refused.
5. **shedskin's `VarLookup`** compiles, and its two callers
   (`python.py:554`, `cpp.py:4436`) match CPython.

## Built 2026-12-05: step 1, a tuple CreationSet whose sym is the class

Tried first through `__pyc_primitive__(__pyc_symbol__("make"), P, 1, "a")`
with `class P(tuple)`, before any lowering exists. Every inherited tuple
method worked unchanged (indexing, `len`, unpacking, printing, `==`,
`hash`), because they dispatch on `sym_tuple->specializers`, which `P`
joins. The stop condition did not trip: the instance's layout is the plain
tuple's in every case. What had to change, each a place that read the
CLASS where a tuple instance needs the TUPLE:

- **`creation_point`** seeded a new CreationSet with one slot per
  `Sym::has`. For `P` that is the class's members, so element 0 was named
  `first` and `p.first` read `1`. A tuple instance's slots come from
  `make` only (`is_tuple_instance_cs`: a tuple sym, and not the class's
  prototype, recognised as `creation_point` already does, by its creating
  Var being the class's `self`).
- **Member reads**: an instance holds no class attributes, so `p.k` reads
  the prototype (DATA only; a method keeps going through the selector
  dispatch, which binds it).
- **`define_concrete_types`** gave a sliced (list-layout) `P` the class sym
  itself as its type, i.e. the prototype's record, and cloned the record
  layout from `P`. Both now come from `sym_tuple`; the class remains the
  type's identity through its creators, which is what `cg_tag_family`
  reads, so `type(p) is P` names `P`.
- **`merge`** (slice, `+`, `*`) built a `P`; CPython builds a plain tuple.
  `structural_assignment` also walked `P`'s `has` as if they were fields.
- **Codegen**: `cg_class_value_of` refused every tuple specializer, so `P`
  had no class object; `cg_is_tuple_type` missed `P`, so the fixed-arity
  bit was not set; and unread-slot elision (ifa/123), which decides per
  class, applied the prototype's unread `__deepcopy__` slot 0 to the
  instance's element 0 and dropped its store. A tuple instance's layout is
  one the runtime indexes, the reason `list` is excluded too.
- `== sym_tuple` tests that decide identity or demand (start-merged
  identity, constant-index reads, the arity and homogeneity demands) ask
  `is_tuple_instance_cs`; the debug-only ones are unchanged.
- The frontend gives a class deriving from `tuple` the tuple's element
  channel, so slicing and iteration have one.

Checked against CPython on C, LLVM and `--strict`: methods and data
attributes of `P`, indexing, slicing, unpacking, iteration, `f(*p)`,
`"%d-%d" % p`, `P` as a dict key equal to the plain tuple, `sorted`/`max`,
`==`, `<`, `+`, `in`, `count`, `index`, `type(p) is P`, `isinstance`, two
`P`s with different position types, and a function taking both a `P` and a
plain tuple. `type(c)` where `c` may be either is refused ("a builtin class
has no class object yet"), not answered: step 2.

Corpus, `check__default__49812041+51ea72c3`: compile_fail 0, CreationSets
3070/882 shapes as before (unchanged from `fb2877c4`), stdout_differs only
othello2 (177). Its three run failures, chaos, rubik2 and tonyjpegdecoder,
are all rc=124 under a load average near 20, the same three
`check__default__de6d444a+b13038f7` recorded under load. Re-taken alone,
each exits 0 (75 s, 71 s, 103 s against 88 s, 87 s, 104 s in
`fb2877c4`), and prints what `fb2877c4`'s compiler printed, except the
`TIME` line each program prints.

A regression test waits for step 3: until the lowering exists the only
way to build a `P` is the primitive, which CPython cannot run.

## 2026-12-06: step 2 measured; a class value is exact

**Found first, and pre-existing (219):** `type(o)` and a variable holding a
class answered the BASE class over a union with a subclass, silently,
under `--strict`:

```python
o = D() if n > 1 else B()      # class D(B)
print(type(o) is D)            # False for a D
k = D if n > 1 else B
print(k.__name__)              # "B" for D
```

The class value was the metaclass sym's abstract CreationSet, which the
lattice reads as "this class or any subclass" (`cs_is_concrete`: no defs,
and it is the sym's `abstract_type`). So `type_union` of the values `B` and
`D` absorbed `D` into `B`. A filter needs exactly that reading (an
inherited classmethod's `cls` admits `D`), so the abstract CS stays as it
is. A class VALUE is now a second CreationSet of the meta sym
(`make_class_value_type`), concrete by `cs_is_concrete`'s own rule, one
per class. A Var naming a class and `typeof` produce it. Filters still
admit it by subsumption. `tests/type_of_subclass_union`. Corpus,
`check__default__f5386706+514be868`: compile_fail 0, run_fail 0,
CreationSets 3070/882 and 22 programs with warnings, both as before,
stdout_differs only othello2.

The same absorption had made `type(c) is P` over `{tuple, P}` print False
for a `P`. It is now refused ("a builtin type has no class object yet").

**Does a record tuple need a class tag?** Measured with `c = P(...) if n >
1 else (n, "y")`, where no split can separate the two (`n` is an int in
both calls). Everything a plain tuple does works on `c` without one:
indexing, `len`, unpacking, `==`, `hash`, a dict key, `P`'s class data.
What needs the class at run time is refused, not miscompiled:

- `type(c)` and `isinstance(c, P)` over `{tuple, P}`;
- a method `P` overrides, dispatched over `{tuple, P}`: `repr(c)` with `P`
  defining `__repr__`, which every NamedTuple does ("no dispatch plan can
  tell the candidates apart", ifa/102).

So a tag is needed only where a plain tuple and a NamedTuple meet in one
value-dependent variable. A `P` and a plain tuple passed to one function
from different call sites are separated by the EntrySet split, as before.
(`list(c)`, `c[0:1]` and iteration fail on any heterogeneous tuple such as
`(int, str)`, a `P` or not, which is a separate limit.)

## 2026-12-06: steps 3 and 5, `typing.NamedTuple`

**Lowering** (`python_ifa_dataclass.cc`, `lower_namedtuple`, beside
`@dataclass` and the enum lowering). A module-level class whose base is
typing's `NamedTuple`, as the module's imports name it, becomes:

```python
class X(tuple):
    _fields = ('a', 'b')
    @__pyc_metamethod__
    def __call__(cls, a, b=<the user's default>):
        return __pyc_primitive__(__pyc_symbol__("make"), cls, a, b)
    @property
    def a(self):
        return self[0]
    ...
    def __repr__(self):              # unless the class defines one
        return self.__class__.__name__ + "(a=%r, b=%r)" % self
```

The constructor is the class's meta `__call__` (the hook the enum shim
uses), so `X(1, b=2)` binds as CPython's `__new__` does. A subclass
inherits it with its own `cls`, so it builds a subclass instance and prints
its own name. A default is evaluated once, in the class body. The lowering
reports CPython's own errors as compile errors:
- a field without a default after one with a default;
- an underscore field name;
- a duplicate field;
- a body that redefines a field, `__new__`, `__init__` or a NamedTuple
  method.

It also refuses another base and the functional form
`NamedTuple("P", ...)`. Not generated, so a use is a compile error:
`_replace` (every keyword is optional, so a per-field "keep" default would
put two types in one parameter), `_asdict`, `_make`, `_field_defaults`.

What the lowering needed underneath:

- **`make` with a class value as its kind.** `make`'s kind was the sym at
  the call site, statically. In a constructor it is `cls`, a formal.
  When the operand is not a type, FA makes one instance per class that
  flows into it. That is exact since step 2, and the EntrySet splits per
  class. The transfer re-runs as the value grows (`add_prim_send_constraints`).
  Codegen reads the kind from the operand's type (`cg_make_kind`), or
  from the meta sym constant propagation leaves there.
- **A class attribute read through an instance** (`p._fields`) reads the
  class's prototype in codegen too, as FA does since step 1: a tuple
  instance holds only its elements (`cg_tuple_instance_proto_var`, both
  backends, beside the class-value path of issues/184).
- **`tuple.__repr__`.** The unrolled method `inject_tuple_methods`
  generates was `__str__`. CPython's tuple defines only `__repr__`, and
  `str()` reaches it through `object.__str__`, so `print(p)` of a subclass
  that overrides `__repr__` (every NamedTuple) printed the plain tuple. The
  generated method is now `__repr__`, and `tuple.__str__` calls it.
- **C backend, a `{None, NamedTuple}` receiver.** `if var:` on a tuple does
  not fold, so `None` stays in the union inside it, and `var.is_global`
  dispatches to `None`'s generated property getter, which only raises. Its
  pointer result was cast straight to the bool destination, which C
  rejects. It now goes through `intptr_t` when that getter's return is not
  scalar. LLVM was already right. An ordinary class escapes this because
  its truth test folds to True.

**Step 5.** `tests/namedtuple_varlookup` is shedskin's `VarLookup`,
`smart_lookup_var` and both callers (`python.py:554`, `cpp.py:4436`) as
written there. It matches CPython on C, LLVM and `--strict`.
`python.py` itself cannot be compiled alone yet:
[196](../196-compiling-shedskin-with-pyc.md) item 1 (`ast`) is still ahead of
it.

**Tests:**
- `tests/namedtuple`: construction (positional, keyword, defaults), field
  and index reads, unpacking, `len`, `==`/`hash` against the plain tuple, a
  dict key, `isinstance`, `type`, `_fields` on the class and an instance,
  `repr`/`str`/`%s`, `sorted`/`max`/`<`, a function taking a NamedTuple and
  a plain tuple, user methods and a class attribute, a subclass with its own
  `__repr__`, and on a homogeneous NamedTuple iteration, `list`, slicing,
  `+` (a plain tuple, as in CPython);
- `tests/namedtuple_edges`;
- `tests/namedtuple_varlookup`;
- two refusals: `namedtuple_field_order_refused`, `namedtuple_functional_refused`.

Corpus, `check__default__884d1ad5+9b4afeed`: compile_fail 0, run_fail 0
(tonyjpegdecoder's load timeout re-run alone: rc 0), stdout_differs only
othello2, 22 programs with warnings, CreationSets 3069/882 (one fewer).

**General tuple limits found on the way.** None is specific to NamedTuple;
each fails the same way on a plain tuple and is a refusal, not a deviation:
- iteration, `list()`, slicing under `--strict`, and `+` of a
  heterogeneous tuple such as `(int, bool)` ("illegal primitive argument
  type 'key'", "mixed basic types");
- `tuple * int` ("unresolved call `__mul__`");
- `tuple.__repr__(self)` called explicitly.

## 2026-12-06: step 4, `collections.namedtuple`

The same generator as the class form (`emit_namedtuple`), reached three
ways at module level:

- `X = namedtuple("X", fields, ...)` becomes `class X(tuple)`;
- `class X(namedtuple("X", fields)): body`, the subclass idiom, becomes
  ONE class with the fields and the body. In CPython the generated base
  sits between X and tuple, so `X.__bases__` differs; `repr`,
  `isinstance`, `_fields` and the methods agree. A body that defines
  `__new__`, `__init__` or a field is refused ("not supported"), since
  there is no separate base for `super()` to reach;
- `typing.NamedTuple`, as before.

The arguments follow CPython's rules at compile time: the field names as
a string (`"x y"`, `"x, y"`) or a list or tuple of strings; `rename=True`
replacing invalid, keyword, underscore and duplicate names with `_i`;
`defaults=` a list or tuple display applied to the rightmost fields;
`module=` accepted. CPython's own `ValueError`/`TypeError` messages become
compile errors. Refused:
- a computed field list or defaults;
- a binding name other than the typename (`_P = namedtuple("P", ...)`),
  because pyc names the class by its binding;
- a call anywhere else, such as inside a function.

`pyc_lib/collections.py` binds `namedtuple` so it can be imported.

Tests:
- `tests/collections_namedtuple`: every argument form, the subclass idiom
  with its own methods and `__add__`, `_fields`, defaults by keyword,
  `%` formatting, sorting, a dict key;
- three refusals: computed field names, a call in a function, and
  `__new__` in the idiom.

Corpus, `check__default__b14a36f1+123b1ab0`: compile_fail 0, run_fail 0
(tonyjpegdecoder's load timeout re-run alone: rc 0), stdout_differs only
othello2, CreationSets 3069/882, the same as step 3's sweep.

## Verification

Tests for each form, against CPython, on both backends and under
`--strict`: construction, field read, indexing, unpacking, `len`, iteration,
`==`/`hash` against the plain tuple, `isinstance(p, tuple)`, `type(p)`,
`repr`, `_replace`, a NamedTuple as a dict key, and a function called with
both a NamedTuple and a plain tuple. A corpus sweep on the default path
after step 1, since it touches tuple identity everywhere.
