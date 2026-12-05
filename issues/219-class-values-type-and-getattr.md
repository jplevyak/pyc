# 219 — class values at run time: `type()`, `__class__`, `__name__`, then `getattr`/`hasattr`

**Status:** open. Filed 2026-12-04 as step 1 of the "Next steps" table in
[the issue index](README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
([196](196-compiling-shedskin-with-pyc.md) item 2). Part A landed the same
day; part B (`getattr`/`hasattr`) is next.

## Symptom

shedskin's visitor dispatch (`ast_utils.py:160`):

```python
method = "visit_" + node.__class__.__name__
visitor = getattr(self, method, None)
```

was refused at every step: `type()` and `getattr` were "not supported by
pyc", and `x.__class__` and `C.__name__` were unresolved members.

Underneath was a silent wrong answer. **A class used as a value had no
run-time form.** Every class value was NULL, so:

```python
c = A if len(sys.argv) > 5 else B
print(c is A, c is B)      # CPython: False True.  pyc: True True
```

and a single class compared by identity (`c = A; c is A`) emitted C naming
an undeclared identifier `A`. A class value was treated as compile-time
only: codegen dropped the moves into a union of classes, and gave the
class's own Var an instance-typed global nothing ever stored to.

## Part A — landed 2026-12-04

**A class value is the address of its family's class object.** Each user
class (with its clones: `cg_tag_family`) gets a canonical descriptor,
`_CG_class_<name>_<id>`, and every tag descriptor of the family points at
it through a new `_CG_TypeObject::cls`. So two clones of one class give the
same class value, and `type(x)` of a tagged instance is one load.

- `pyc_c_runtime.h`: `_CG_TypeObject` gains `cls`.
- `codegen_common`: `cg_class_value_of`, `cg_class_object_name`, and the
  two plans both backends ask, `cg_typeof_plan` (one class: a constant; a
  union of tagged classes: through the tag) and `cg_class_name_plan`.
- C: class objects emitted before the tags; a class-valued Var's text is
  `((_CG_any)&_CG_class_…)`; `simple_move` moves class values.
- LLVM: tags were bare `i64` placeholders compared by address. Every
  descriptor is now `{ i32, ptr name, ptr cls }`, the name a pyc string so
  `__name__` of a dynamic class value is a load. `value_for_var` returns the
  class object for a class value.
- `type(x)` (one argument) and `x.__class__` lower to the existing `typeof`
  primitive at the call site, as `isinstance` does, so each site keeps its
  own argument type. `type` is bound in `__pyc__/05_builtins.py` for a use
  as a value; the three-argument form is refused by arity.
- `c.__name__` lowers to a new IF1 primitive, `class_name` (62, appended
  so no index moves). The analysis types it `str`, and a non-class argument
  is a violation (CPython's `AttributeError`, at compile time).
  This closes [190](closed/190-class-name-attribute.md).

Not yet: a builtin class or `None` as a value (`type(3)`, `type(None)`),
which codegen refuses by name of the reason; a class value's `==`, hash
and repr (a dict keyed by `type(op)`, as shedskin's `graph.py:1346` is);
calling a union of classes (`c()`).

Tests: `tests/class_value_identity.py`, `tests/type_and_class.py`,
`tests/class_name_dispatch.py`, and 190's `tests/class_name_attribute.py`,
each against CPython on both backends and under `--strict`.

Verification: `make test` 627/0 on both backends, all 18 IR phases. Ten
codegen goldens re-blessed, each diff only the class object and the tag's
`cls` (C) or the descriptor struct (LLVM). Corpus `check` sweep
`check__default__4e74d0ea+64b8d1c3`: every verdict, warning count and
contour count unchanged; one more symbol in every program (the `type`
builtin). The sweep's compile wall read 1297 -> 1599 s, every program
slower by a similar fraction; timed alone against HEAD, interleaved, the
difference is noise (medians: doom 11.84 -> 11.59 s, msp_ss 18.60 ->
18.66 s, rubik 22.70 -> 22.78 s), so it was machine load.

## Part B — `getattr` / `hasattr`

**Done 2026-12-04: a literal name with no default.** `getattr(o, "name")`
is lowered at its call site to the member read `o.name` (a bound method
included, over a union of classes too). Any other form reaches the
builtin's body in `__pyc__/05_builtins.py`, which reads a member no class
has, so it is a compile error whose message names what is missing.
`tests/getattr_literal_name.py`.

**Decided 2026-12-04 (author): track unset fields at run time.** `hasattr`
and `getattr(o, "f", default)` on a DATA field depend on whether the field
has been assigned, and pyc has no such notion: every instance holds every
field its class ever writes. That is a silent wrong answer on its own,
under `--strict` too:

```python
class A:
    def __init__(self): self.n = 1
    def fill(self): self.cache = [self.n]
a = A()            # fill() never runs
print(a.cache)     # CPython: AttributeError.  pyc: [1]
```

So a field that may be read before it is assigned gets a run-time "set"
state; a read of it while unset raises `AttributeError`, and `hasattr` /
`getattr`-with-default test it. Methods and class attributes need none of
this.

### Stage 1 measurement: which fields need tracking

A field needs no state when, on every path through the `__init__` that
runs, it is assigned before any read of it and before `self` escapes (a
method call on `self` whose callee may read it, `self` passed or stored, a
base `__init__` that lets it escape). Measured on the corpus with CPython's
`ast` ([219-measure-unset-fields.py](219-measure-unset-fields.py); method
calls on `self` are followed into the class's own method, the call graph's
answer approximated):

| rule | tracked fields | programs |
| --- | --- | --- |
| leading `self.f = …` statements only | 273 of 935 (29 %) | 37 of 84 |
| flow over `__init__` (`if`, loops, `raise`, base `__init__`) | 121 (13 %) | 23 |
| plus calls on `self` followed into the method | **96 (10 %)** | **20** |

What remains is mostly two-phase initialisation, where a separate method
sets the fields after construction: go's `Square.set_neighbours()`, mao's
`Isect.reset()`, loop's `Union_find_node.init()`, astar, and kanoodle's
dancing-links `Column` pointers. Statically those can be read unset, so
their reads carry a check, and some are hot (kanoodle's links, go's
neighbours).

**Stop condition hit** (written before measuring: report if tracked fields
are common in hot classes). The plan to measure next, before building it
everywhere:

- a pointer field whose type excludes `None` uses NULL as "unset": no
  space, one compare per read, the shape of 218's list bounds check;
- a scalar or `None`-able field gets a bit in a per-object word;
- the read's out-of-range arm goes straight to the handler, as 218's does.

Cost to measure on kanoodle, go and loop; refuse to land if any is more
than a few percent slower without a written reason.

### Then `hasattr` and a default

What shedskin uses: constant names (`hasattr(node, "lineno")`,
`getattr(node, "level", None)`, on AST node unions where some classes have
the field and some do not) and one computed name, the visitor above.

What shedskin uses: constant names (`hasattr(node, "lineno")`,
`getattr(node, "level", None)`, on AST node unions where some classes have
the field and some do not) and one computed name, the visitor above.

- A constant name over a union, with a default or as `hasattr`, is a
  per-class answer: a primitive the analysis resolves per CreationSet (the
  field's type, or the default's), and codegen as a static answer when the
  classes agree, else a tag compare.
- A computed name produces a union of bound methods, one per class
  attribute the name can match. Calling that union is refused today
  (ifa/121: `h = a.p if c else a.q; h()`). The visitor's case needs more:
  the method chosen depends on `node`'s class, so the analysis must keep
  that correlation (a `visit` contour per node class) rather than call every
  `visit_*` with every node type.

Stop condition for B, written before building it: if the visitor's
`getattr(self, "visit_" + …)` cannot be typed without calling a `visit_*`
method on a node class it does not handle, the computed form needs the
contour split described above, and that is filed and built separately
before B lands.
