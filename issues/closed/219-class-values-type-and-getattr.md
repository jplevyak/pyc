# 219 — class values at run time: `type()`, `__class__`, `__name__`, then `getattr`/`hasattr`

**Status:** closed 2026-12-05. Filed 2026-12-04 as step 1 of the "Next
steps" table in
[the issue index](../README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict)
([196](../196-compiling-shedskin-with-pyc.md) item 2). Part A (class values,
`type`, `__class__`, `__name__`) landed 2026-12-04. Part B landed in four
steps: `getattr` with a literal name (2026-12-04), unset fields raise
`AttributeError`, `hasattr` and `getattr` with a default, and a computed
name, the visitor (all 2026-12-05).

**Corrected 2026-12-06:** `type(o)` over a class and its subclass
(`{B, D}`), and a variable holding either class, answered `B` for a `D`
silently. The class value was the meta sym's abstract CreationSet, which
reads as "or any subclass". Fixed in
[220](../220-a-tuple-that-carries-its-class.md#2026-12-06-step-2-measured-a-class-value-is-exact).

Every `getattr`/`hasattr` in shedskin's own source compiles: literal names,
the visitor (`ast_utils.py:160`), and `makefile.py:451/871`, where the name
is a parameter each caller passes a different literal (the analysis splits
the helper by the string it receives; checked against CPython on C, LLVM
and `--strict`). The three gaps below block nothing that shedskin or the
corpus uses, and none is a silent deviation, so none keeps this open:

- a computed `getattr` with no default, naming a member that may be
  unset, is a compile error where CPython raises `AttributeError` (a
  refusal, not a wrong answer; shedskin's one use checks `hasattr` first);
- a name grown in a loop is never a constant and is refused, by design;
- `getattr`/`hasattr` with keyword arguments reach the refusing body.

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
  This closes [190](190-class-name-attribute.md).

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
`ast` ([219-measure-unset-fields.py](../219-measure-unset-fields.py); method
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

**Measured 2026-12-05 (C backend, throwaway prototype).** Each field the
stage 1 script names got the check on its single-class reads: a NULL test
for a pointer field whose type excludes `None`, else a bit set by the
store. The unlikely arm traps, which issues/218 measured as costing the
same as a handler arm. Output identical to the unchecked build (no false
trap). Medians of 7, interleaved:

| program | checked reads | no check | checked | cost |
| --- | --- | --- | --- | --- |
| kanoodle | 62 | 1.271 s | 1.382 s | **+8.7 %** |
| go | 94 | 7.751 s | 7.966 s | +2.8 % |
| loop | 17 | 21.35 s | 22.12 s | +3.6 % |

kanoodle is over the limit. Its `Column` is two kinds of node built by one
class: `Column()` and `Column(name)` set different fields in `__init__`,
the rest are linked in afterwards, and `left`/`right`/`up`/`down` hold
`None` in one branch, so they take the bit, an extra load per read, in the
dancing-links inner loop. Not landed.

**Second prototype, 2026-12-05.** Two refinements, each an arm, medians of
7 interleaved (fresh baseline):

- *sentinel*: a `None`-able pointer field starts as a unique "unset"
  pointer stamped into the class prototype, which every instance copies;
  the read compares the loaded value with it, so no extra load and no
  store-side work;
- *dominated*: no check where a check or store of the same field on the
  same object Var dominates the read (a set field never becomes unset).

| program | no check | bit | + sentinel | + dominated |
| --- | --- | --- | --- | --- |
| kanoodle | 1.251 s | +7.3 % | **+3.4 %** | +4.8 % |
| go | 7.597 s | +1.9 % | +2.8 % | +2.5 % |
| loop | 21.25 s | +1.7 % | +0.9 % | +1.6 % |

Checks emitted (sentinel / bit): kanoodle 20/7 with the sentinel, 18/7
with dominance; go 0/47 then 0/45, its tracked fields being `int`s
(`Square.color`, `ledges`); loop 5/6. Output identical to the unchecked
build in every arm.

So the sentinel is worth having (kanoodle halves), and dominance within a
function removes almost nothing: the hot reads are of different objects
(`c.right.left`), each read once per function. The differences between
the last two columns are within run-to-run noise (about 2 %). What is left
is about 3 % on the three programs with two-phase initialisation, and
nothing on the 64 programs with none.

### Built 2026-12-05: unset fields raise `AttributeError`

A read of a field the class may leave unset raises CPython's
`AttributeError` (`'Node' object has no attribute 'next'`), catchable, on
both backends and under `--strict`.

- **Which fields** (frontend, `python_ifa_unset.cc`): definite assignment
  over the `__init__` that runs (C3 MRO, base `__init__` calls, `super()`,
  methods called on `self`), stopping where `self` escapes. The class's
  prototype records the fields set at construction
  (`Sym::construction_set_fields`). A read of any other self-stored name,
  or of a name stored through a non-`self` receiver, lowers to the checked
  read `prim_period_checked`: `.`'s variant carrying a message and the
  raiser `__pyc_attribute_error__` (`__pyc__/08_exception.py`), followed by
  an exception check. `PYC_UNSET=0` turns it off; `PYC_DBG_UNSET=1` prints
  each class's answer.
- **Analysis** (`fa_prims.cc`): the raiser edge is applied only when some
  receiver CreationSet's class may lack the field
  (`cs_field_may_be_unset`). Otherwise the read is a plain one and costs
  nothing. `dead.cc` keeps a checked read that can raise, and a store to
  such a field even when its value is never read, because the store is
  what marks it set.
- **Representation** (`codegen_common`, `cg_unset_repr`), chosen per
  class FAMILY and field. Clones may share a class tag, and then nothing
  at run time tells them apart. kanoodle's two `Column` clones raised a
  false error until this was per family:
  - a pointer whose type excludes `None`: NULL until stored;
  - a `None`-able pointer, including a union of pointers (`_CG_any`) or
    `None` alone: a sentinel, the address of `_CG_unset_sentinel`,
    stamped where the object is made (`P_prim_new`, and `P_prim_clone`,
    whose copy covers only the prototype's own layout). Used only when
    every read of the field is checked;
  - anything else: a bit in `__pyc_set` words, set by every store.
- **The check**: one compare before the load. A receiver of several types
  tests by class tag; a `None` member needs no tag test, because the
  receiver's None check precedes the read. The raising arm goes straight
  to the exception check that follows, as 218's subscript check does.

Two existing bugs surfaced and are fixed:

- **A function whose only raise was a checked read** never had its call
  sites armed (`compute_can_raise` ran before the analysis that chose the
  checked names), so the caller dereferenced NULL. It now runs after, and
  `collect_can_raise` counts a checked read as raising.
- **A raise inside a generator body reached the caller of `next(g)` as
  `StopIteration`.** This was true of any `raise`, not only a checked
  read. `compute_fun_can_raise` did not know that resuming a generator
  can raise, which `compute_es_can_raise` already did, so `next()`'s test
  for the body's pending exception was folded away. Fixed by the same
  rule (`resumes_generator`).
  `tests/generator_raise_through_next.py`.

Tests:

- `tests/unset_field_attribute_error.py`: a union receiver, augmented
  assignment, `getattr`, and a generator;
- `tests/unset_field_representations.py`: one field of each
  representation.

Each is checked against CPython on both backends and under `--strict`.

Verification: `make test` 631/0 on both backends, all 18 IR phases, no
golden changed. Corpus `check`, same binary, with and without
`PYC_UNSET=0` (`check__default__f4f91139+0d39eac9` against
`check__PYC_UNSET_0__f4f91139+0d39eac9`):

- every compile, warning, run and stdout verdict is the same on all 78
  programs;
- kmeanspp timed out under the sweep's load with tracking on, and runs in
  88 s on against 91 s off alone, with the same output;
- `othello2` differs from CPython in both arms, as it did before this
  work;
- 43 programs gain up to 3 EntrySets and up to 35 CreationSets (the
  raiser and the `AttributeError` it constructs), and `sudoku3` loses 3
  EntrySets.

Cost, medians of 7 interleaved runs, machine load 16 to 30 from other
jobs:

| program | C | LLVM | checks (sentinel / NULL / bit) |
| --- | --- | --- | --- |
| kanoodle | +7.0 % | +2.9 % | 53 / 2 / 7 |
| go | +2.4 % | +3.7 % | 0 / 54 / 53 |
| loop | −4.0 % | +2.1 % | 5 / 6 / 6 |

Under this load the noise is several percent (loop reads faster with the
checks on C), so these numbers bound the cost at a few percent rather than
measure it. Before the per-family representation and the sentinel for
pointer unions, kanoodle was +30 % or more, because its links had become
bit fields with a load-OR-store on every write.

Not covered yet:

- `del o.attr` is a no-op;
- the synthesized `__deepcopy__` and dataclass methods read fields
  unchecked (a field they read takes the bit rather than the sentinel);
- a contour where the field is never assigned at all is still refused at
  compile time ("unresolved member"), not raised at run time;
- `Cls.x = v` after instances exist is not seen by them;
- `Color` (enum) lists `_name_` twice in its members. Codegen uses the
  first; the duplicate is unexplained.

### Then `hasattr` and a default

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

### Built 2026-12-05: `hasattr` and a default, with a literal name

- **The primitive `has_attr(obj, sel)`** (IF1 index 63, `prim_data.dat`)
  answers per CreationSet (`cs_has_member`, `fa_prims.cc`): YES for a
  member of the class (a field set at construction, a method, a class
  attribute), NO for none, MAYBE for a field the class may leave unset.
  A builtin receiver (`list`, `str`) has its methods as functions, not
  members, so they are found by dispatch on the selector
  (`type_has_method`). A class value answers from the class's own
  attributes, which the frontend now records on the prototype
  (`Sym::class_attrs`); instance fields are not among them.
- **`getattr(o, "f", d)`** is lowered to `o.f if has_attr(o, "f") else d`,
  with `d` evaluated first, as CPython does.
- **Narrowing.** An IF on `has_attr` restricts the receiver in each branch
  (`RP_MayHaveMember` / `RP_MayLackMember`), so in
  `if hasattr(it, "value"): it.value` over a list of unrelated classes the
  read meets only the classes that have the field. Before this it was an
  "unresolved member" error.
- **Codegen** (`cg_has_attr_plan`, both backends): a constant when every
  type of the receiver answers alike; otherwise the receiver's class tag
  chooses, and a MAYBE tests the field's set state with the same test a
  checked read uses (`c_unset_cond`, `llvm_unset_cond`). None answers no
  and is tested first. Fields that `has_attr` tests are tracked like
  fields that checked reads test (`cg_plan_unset_fields`).
- **Refused:** a name that is not a literal string reaches the library
  body, whose read of `__pyc_hasattr_needs_a_literal_name__` /
  `__pyc_getattr_needs_a_literal_name__` is an unresolved member at
  compile time.

Verification: `tests/hasattr_getattr_default.py` matches CPython on C,
`-b` and `--strict`. `make test` green. The corpus `check` sweep
(`check__default__de6d444a+b13038f7`) has the same verdicts as the
previous commit's. No corpus program calls either function. CreationSets
rise by one in 76 programs, the library function `hasattr`. pylife falls
from 1555 to 1533; adding any unused function to `05_builtins.py` does
the same, so this reflects the analysis's sensitivity to the order of
definitions, not this change.

### Built 2026-12-05: a computed name (the visitor)

`getattr(self, "visit_" + node.__class__.__name__, None)` compiles, and
`visit_Name` is analysed only with a `Name`: the stop condition below was
not hit. Five pieces:

- **The name is a value the analysis can know.** `class_name` gives one
  constant string per class; `strcat` folds two strings that are each ONE
  constant (as the numeric operators fold), so a union of constants is
  `str`. Folding pairwise would never stop on a string grown in a loop.
- **`to_symbol(name)`** (prim 64) maps a constant string to the member
  symbol, so `.` and `has_attr` keep taking symbols and their method
  dispatch is unchanged. A name the analysis does not know is a
  violation: the DEMAND. Its message says the name is not known at
  compile time.
- **The demand backtracks to the formal that decides it**
  (`collect_violation_imprecisions`, `[namebt]` under `IFA_DBG_NAMEBT`).
  `class_name`, `strcat` and `typeof` connect operand to result through a
  temporary that passes no values, as the numeric operators do. The walk
  follows every flow back, into a callee only through a call result
  (`"visit_" + n` runs in `str.__add__`), and out of it only to contours
  already on its path, never to the callee's other callers. Each formal
  holding a union is handed to the type splitter. `visit` splits by node
  class; the demand alone decides whether, the walk only names where.
- **After cloning** (`resolve_computed_selectors`, ifa.cc) each computed
  selector is replaced by the one symbol its contours resolved, so every
  later pass reads a literal selector. Contours that disagree are a
  compile error.
- **A call that passes a union of node classes** reaches several clones of
  `visit` with one receiver: ifa/121's ambiguous arm, which called the
  receiver's slot (wrong, and refused under `--strict`). A new dispatch
  plan (`poly_dispatch_class_plan`, beside ifa/185's arity plan) applies
  when the candidates are clones of ONE function, the receiver does not
  separate them, and one argument's formals hold disjoint tagged classes
  covering what the call passes: each case tests that argument's tag and
  calls its clone directly. Two layouts of one class that different clones
  take (two `BinOp` shapes) get their own tags, by the same demand rule as
  ifa/206 (`cg_arg_dispatch_demand`).

Verification: `tests/getattr_computed_visitor.py` (a recursive tree, a
heterogeneous list, a name held in a variable, class names in a list)
matches CPython on C, `-b` and `--strict`, with no warnings. `make test`
green. Corpus `check` (`check__default__fb2877c4+08f1e325` against
`de6d444a+b13038f7`): no verdict worse; three runs that timed out in the
earlier sweep, taken under load, now pass. Contours moved in five
programs, +10 EntrySets and +17 CreationSets in all; pylife is +13 of the
CreationSets, and pylife moves by 22 when an unused function is added to
the library.

Gaps:

- a computed `getattr` with no default reads without the unset-field
  check, so a missing member is a compile error, not `AttributeError`;
- a string grown in a loop is never a constant, so a name built that way
  is refused;
- `getattr` with keyword arguments still reaches the refusing body.

Stop condition for B, written before building it: if the visitor's
`getattr(self, "visit_" + …)` cannot be typed without calling a `visit_*`
method on a node class it does not handle, the computed form needs the
contour split described above, and that is filed and built separately
before B lands.
