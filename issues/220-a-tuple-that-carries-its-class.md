# 220 — a tuple that carries its class: `typing.NamedTuple`, `collections.namedtuple`

**Status:** open. Filed 2026-12-05 as step 2 of the "Next steps" table in
[the issue index](README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
([196](196-compiling-shedskin-with-pyc.md) item 4,
[217](217-which-library-gaps-are-necessarily-dynamic.md) fix 2).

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

[196](196-compiling-shedskin-with-pyc.md) item 4 notes that the
frozen-dataclass lowering of [195](195-typing-and-dataclasses.md)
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

## Verification

Tests for each form, against CPython, on both backends and under
`--strict`: construction, field read, indexing, unpacking, `len`, iteration,
`==`/`hash` against the plain tuple, `isinstance(p, tuple)`, `type(p)`,
`repr`, `_replace`, a NamedTuple as a dict key, and a function called with
both a NamedTuple and a plain tuple. A corpus sweep on the default path
after step 1, since it touches tuple identity everywhere.
