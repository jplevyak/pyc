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

## Verification

Tests for each form, against CPython, on both backends and under
`--strict`: construction, field read, indexing, unpacking, `len`, iteration,
`==`/`hash` against the plain tuple, `isinstance(p, tuple)`, `type(p)`,
`repr`, `_replace`, a NamedTuple as a dict key, and a function called with
both a NamedTuple and a plain tuple. A corpus sweep on the default path
after step 1, since it touches tuple identity everywhere.
