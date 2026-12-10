# 225 — a recursive visitor over a heterogeneous tree does not converge

**Status:** closed 2026-12-09, filed 2026-12-08 for
[196](../196-compiling-shedskin-with-pyc.md) Step 4. The `Counter` visitor
below (`ast.NodeVisitor` from the generated `pyc_lib/ast.py` over a parsed
tree) compiles under `--strict` in about 32 s and prints CPython's `4` on
both backends. What it took:

- the stage-0 HOIST, now the default (b1bdbc8c): a confluence of tagged
  user classes sharing a user-defined ancestor is declined, and split only
  on a demand. Every one of the 19 tests it first broke now has a
  demand-driven exit (the sections below, one per mechanism);
- the stall guard's baseline restarts when a pass reaches a function for
  the first time (d5e9d6e6), and a repeating backtrack nomination no
  longer suspends the guard (e0741a04).

The one case still failing, a Constant's `value` read over the whole
`ast.walk`, is a different problem. It moved to
[226](../226-a-constants-value-over-the-whole-ast-walk.md).

## Symptom

`ast.NodeVisitor` from the generated `pyc_lib/ast.py`, used on a parsed
tree:

```python
import ast

class Counter(ast.NodeVisitor):
    def __init__(self):
        self.names = 0
    def visit_Name(self, node):
        self.names += 1

c = Counter()
c.visit(ast.parse("f(x, g(y))\n"))
print(c.names)                   # CPython: 4 (f, x, g, y)
```

```
pyc_lib/ast.py: error: the attribute name is not known at compile time:
getattr and hasattr need a name the analysis can compute (issues/219)
```

`visit` builds `"visit_" + node.__class__.__name__`, which is the shape
issues/219 compiles: the name demand backtracks to the formal `node`, and
`split_edges` splits `visit` per receiver class so each contour's name is
one constant. `tests/getattr_computed_visitor.py` (3 classes) passes.

## What happens at 60 classes (measured)

`generic_visit` calls `self.visit(child)` for every `child in
node._children()`, so the formal holds ~60 node classes on one edge.

1. **Two groups per pass are too slow.** `split_edges` is bounded to two
   groups (ifa/146, ifa/148): it peels one class per pass
   (`IFA_DBG_SPLITEDGES`: spans 29 → 28 → 27 → 26 → 25 over passes
   18–40). The violation does not improve until the last class is peeled,
   so the stall guard (`nonimprove_limit`) stops the analysis after 7.

2. **Partitioning by class in one step does not converge either.** I tried
   a partition keyed on the demand: for a formal the computed-name demand
   reached, one part per class, with that class's CreationSets together
   (the minimal partition the demand admits). It splits as intended
   (`es=1034 recv spans=29 -> 29 class group(s)`). But each per-class
   `visit` calls `generic_visit` on its own class, whose
   `self.visit(child)` brings a NEW union, that class's children's classes.
   That union lands in a new `visit` contour of 61 or 127 types (es 1460,
   1461, 1537, 1564, ...), which splits again on the next wave. The stall
   guard stops it at about pass 40. Not committed. The change was ~35
   lines: a `name_demand_formals` set filled where
   `collect_violation_imprecisions` names the formal, and a by-class
   branch in `split_edges` ahead of its two-group one.

The fixed point the analysis should reach is the one shedskin has: ONE
`visit` contour per node class, every call site dispatching to it by the
argument's class tag. Each wave above instead mints fresh union-holding
contours rather than routing the new edges to the per-class contours that
already exist. Look first at how a new edge into `visit` is bound
(`make_entry_set` / `find_or_make_filtered_entry_set`, which reuses the
first contour whose filters do not contradict). The question is why an edge
carrying `{Name, Call, ...}` gets a new unfiltered contour, rather than
being split across the existing `{Name}` and `{Call}` ones as it is bound.

## Per-class partition at binding (2026-12-08, uncommitted)

Traced with the by-class experiment re-applied (`IFA_DBG_SPLITEDGES`, a
binding probe):

- **None rode in every class part.** `split_edges` puts a None that rides
  with pointers into each part's filter, so a `{Name, None}` product never
  matched an existing `{Name}` one and every wave re-made the classes. A
  computed name distinguishes None (`visit_NoneType`), so under this demand
  None is a part of its own. That alone took duplicates to zero.
- **Partly covered edges minted mixed contours.** `find_fanout_entry_sets`
  fans an edge only when existing filtered contours cover ALL its types. At
  pass 28 only statement classes had contours, so each new `generic_visit`
  contour's edge got one fresh contour of 30-60 classes, which waited ~10
  passes for the split stage while violations climbed (to 231).

Implemented in `fa.cc` (`class_partition_demand`, `class_home`,
`route_by_class`):

- the namebt walk records the formal as a per-function DECISION when it
  holds two or more classes (one class of several constants is left alone);
- `make_entry_set` routes every edge into such a function to its classes'
  contours as it is bound, ahead of the recursion and split-lineage routes;
- `repair_filtered_edge_coverage` sends each uncovered CreationSet to its
  class's contour, not to one new contour of all of them;
- the split itself uses the same `class_home`, which widens a class's
  contour to a new CreationSet of that class instead of making another.

Result on the `Counter` program: `visit` gets exactly one contour per class
(96, each made once, `IFA_DBG_CLASSPART`), and no mixed contour is made after
the first split. `make test` is green (656/0/16 on both backends), and the
corpus `check` sweep (`check__default__31f2a76e+28e7544d`) matches the
previous one program for program, contour counts included.

**It still does not compile.** `str`, `int64` and None reach `visit`
(`unresolved member '_children' of class 'str'`, `'node' holds both a number
and an object ( int64 Add )`): every `_children` builds `c = []`, and those
lists share a list CreationSet with unrelated lists (identifier lists,
`Dict.keys`). That merge is pyc's, not the program's, and it is the next
step: backtrack the demand from `visit`'s formal to the merged list contour
and partition it (closed/152's route). The stall guard stopped the run at
pass 51 (11 min), measuring against a best of 3 violations from pass 6,
before `visit` was first split.

## None among the children: two codegen fixes (2026-12-08, uncommitted)

A 70-line model (`tests/visitor_none_child.py`: Name/Call/Dict nodes,
`Dict.keys` holding None, a method visitor) compiled with no diagnostic and
aborted at run time in `visit`'s None clone; `--strict` refused
`self.visit(child)` (ifa/121's ambiguous arm). The None in `child` is NOT
a demand: `c = []` and `keys` share a start-merged list CreationSet, and
{None, Name} is a nullable pointer; a method call on None alone is CPython's
AttributeError, which `gate_send` treats as such, not as a violation. With
the class partition, None is simply one more clone, so the call must choose
it. Two fixes:

- `poly_dispatch_class_plan` (codegen_common.cc, both backends) refused
  any clone whose formal is None (no class tag). A None clone is now a case
  of its own, tested first with a null test; the tag tests after it are
  null-safe.
- DCE (`dead.cc`, issues/223's liveness rule) indexed the call by the
  callee's formal positions, but a method call is still the bound-method
  closure call `[closure, child]` there, so `child` was never kept live and
  the dispatch tested `null`. It now looks through the closure
  (`direct_send_rvals`, nil_receiver_var's mapping from ifa/184).

The model matches CPython under `--strict` on both backends; `make test`
657/0/16.

## The real program does not converge (measured 2026-12-08)

On `pyc_lib/ast.py` the same `Counter` program still fails, and the cause
is not the list merge:

- No list CreationSet mixes `int64` or `str` with node classes
  (`IFA_DBG_CSVARS=list`, `IFA_DBG_ELEMCONF`). The `c` lists are separated
  from the `int`/`str` lists.
- `visit` contour es2065 holds `node = {int64}`; its in-edges come from two
  `generic_visit` contours (es1383, es1418), whose `child` therefore holds
  `int64` beside node classes (`IFA_DBG_FUNES=visit`). In the small model
  the list iterators separate cleanly, one per list.
- With the stall guard relaxed (`IFA_NONIMPROVE_LIMIT=400
  IFA_STALL_LIMIT=400`), FA was still running after 40 minutes. So it is not
  the guard stopping a run that would converge: the analysis does not reach
  a fixed point at this scale.

Next: find what grows per pass on the relaxed run (contours per function
per pass, which demand each split answers), on a mid-size model with many
node classes so a run takes seconds; and trace where `generic_visit`
es1383's `child` gets `int64` (`node._children()`'s result, or the
iterator over it).

## What the real program keeps splitting (measured 2026-12-08)

A per-pass probe (contours gained per function, and the stage that minted
each; diff kept out of tree) on the `Counter` program:

- Growth comes in WAVES, one layer of the call chain per wave: `visit`
  (+29, +25, +41), then `generic_visit` (+44, +42, +13), `_children`
  (+18), the list-iterator methods (`__init__`/`__pyc_more__`/`__next__`,
  +13 each), `__getitem__`/`len`, then `str.__add__` (+66) for the new
  classes' names. Violations rise and fall (3 -> 1054 -> 3 -> 232 -> 63 ->
  174), so the stall guard reads it as no progress.
- To pass 45, stage 0 (`TYPE_CONFLUENCE`) minted 108 `generic_visit`
  contours, 146 `str.__add__`, 54 `__next__` and 41 `_children`
  contours; the rest are first contours made at binding.

Stage 0 fires on a CONFLUENCE (`collect_type_confluence`: an AVar whose
type has more than one source's), not on a violation. `generic_visit`'s
`node` receives one class from each per-class `visit` contour, so the
confluence is a union of distinct pointer-shaped classes, all subclasses
of the user-defined `AST`. By the rule in AGENTS.md ("classes sharing a
user-defined ancestor are legitimate polymorphism and must be HOISTED, not
split"), `node._children()` over that union is a method-slot dispatch, and
nothing about it asks for per-class `generic_visit` contours. Splitting it
is what makes `_children`, the lists, the iterators and the names follow,
one wave each.

Only `visit` needs per-class contours (its computed name). The question
for the next step is whether stage 0 should decline a confluence that is a
union of classes sharing a user-defined ancestor when no violation asks
for it. That changes the default splitter for every program, so it is a
design decision, measured against the corpus before landing.

## Hoisting at stage 0: it works for the visitor and breaks 19 tests (2026-12-08)

Tried as asked: `collect_type_confluence` declined an EntrySet confluence
whose union is user classes sharing a user-defined ancestor (None aside),
transitively over `specializes`. With it:

- the `Counter` program compiles under `--strict` in **27 s** (FA 17 s),
  prints CPython's `4` on both backends; `generic_visit` stays one contour
  and `_children` dispatches through the method slot;
- one more fix was needed and is KEPT: a class that reaches a
  class-partitioned call after the call was routed got no contour (`None`
  was dropped silently). `route_new_classes`, run at the end of
  `reroute_uncovered_edges` (after its stale check, which otherwise unbound
  the copy before it ran), gives each such instance or None its class's
  contour; a scalar is left to the violation it is.

But `make test` failed **19** tests, every one compiling again with the
hoist off: `receiver_union_correlated_field` (ifa/174's richards shape:
`Task.run` reads `self.handle`, whose class follows `self`'s), `enum_*`,
`logging_*` (blind-cast layout `StreamHandler`/`RootLogger`, a codegen
refusal), `ctypes_*`, `dict_subclass`, `defaultdict_eq`, `namedtuple`,
`pathlib_pure`, `collections_*` (timeouts). In each, stage 0's split of a
related-class union is doing work no later stage redoes: the demand is
observed in a CALLEE, a caller, or codegen's layout check, not in the
contour that holds the union. Gating the hoist on "this contour has no
violation" recovered none of them.

So "hoist related classes unless a violation asks" is the right SHAPE for
the visitor but needs the demand paths first: each of those 19 must be
reached by a demand (ifa/174's backtrack generalized, a layout conflict as
a demand) before stage 0 can stop splitting on the fact. The hoist is
backed out; `route_new_classes` stays (make test 657/0/16 with it).

`generic_visit` is exactly the correlated shape: each class's `_children`
returns different child classes, so per-class contours are MORE precise;
the cost is the wave-per-layer cascade above. The two ways forward:

1. demand-gate stage 0 for related-class unions, building the demands the
   19 tests need (large; it is ifa/146's direction);
2. keep stage 0 and make the cascade converge: each wave is one layer
   (visit -> generic_visit -> _children -> list -> iterator -> names), so
   it is finite; measure whether the stall guard alone stops it once the
   baseline is reset per new demand, and what a pass costs at ~2000
   contours.

## Option 1 in progress: demands for what the hoist stops splitting (2026-12-08)

The hoist is back behind `PYC_HOISTCONF=1` (off by default) while the
demands the 19 tests need are built. Three demand paths so far, all
default-on and inert without the hoist (make test 657/0/16 with it off):

1. **ifa/174's backtrack reaches a field WRITE.** A load whose receiver is
   one class can still read a union when one writer contour
   (`Task.__init__`'s `self.handle = r`) stores each class's record into
   all of them. The store's tval has the object as its container, so the
   walk now splits the writer by the class it writes.
2. **The backtrack stops at a formal where the union FORMS**: no single
   caller brings all of it (`__pyc_enum_add__(cls, m)`, called once per
   enum class). A formal every caller brings the whole union to is not the
   confluence and the walk continues (without that, `receiver_union_*`
   split `ATask.fn` by `r` and left a dead contour).
3. **A correlated field read exempts its receiver from the hoist**: a load
   whose receiver holds several classes reading a non-method field whose
   type differs by class.

A fourth, route 4 handing the receiver of a union-receiver load on a
demanded CreationSet's walk to stage 5, fixed no test and gave `voronoi2` an
ambiguous dispatch (5 warnings, refused under `--strict`); deleted.

With the hoist on, 6 of the 19 now pass and match CPython
(`receiver_union_correlated_field`, `enum_basic`,
`list_mul_element_cross_contamination`, `constant_value_isinstance`,
`defaultdict_eq`, `dict_of_mapping`), and the visitor still compiles in
28 s with CPython's answer. What remains, by mechanism:

- **A field WRITE on a union receiver** (`logging_*` x4, `ctypes_pointers`):
  `Filterer.__init__` writes `self.filters` with `self` =
  `{StreamHandler, RootLogger}`, and `filters` is `e52` in one and `e46` in
  the other. Fixed by the shared-offset layout below, not by per-class
  arms: a hoisted contour is only sound if the fields it touches sit at one
  offset, which is what cloning had been quietly standing in for.
- **A self-sustaining element merge** (`enum_init_methods`, probably
  `dict_subclass`, `collections_*`): all six `__pyc_members__` lists start
  in one list CreationSet; its element union makes `__pyc_enum_add__`'s
  `x` a union, which is returned into `Planet.MERCURY` etc. and appended
  again. Every writer carries the whole union and route 4 has one assign
  set. Stage 0 used to split early enough that the cycle never closed.
- **Not yet triaged**: `array_float_typecodes`, `namedtuple`,
  `pathlib_pure` fail with no error line.

## The shared-offset layout (2026-12-08)

Why the hoist broke `logging`: before it, stage 0 cloned every method per
receiver class, so no store ever went through a value of two classes, and
the layout never had to agree across classes. Member indices are per class
(the frontend's `has` order), so a field an ancestor introduces sits at a
different index, and offset, in each descendant.

`cg_plan_shared_layout` (`ifa/codegen/codegen_common.cc`), run before any
record is laid out, in both backends:

- **Sets.** Classes that one variable may hold (its codegen union, or FA's
  classes over every contour it had: `Enum.__str__`'s `self` is `_CG_any`
  to codegen and `{Color, Shape}` to FA) are one set: any of them may be
  blind-cast to another.
- **Shared fields.** A field read or written through a value of several
  classes (a dead field read counts: a method call reads its slot through
  one, ifa/184) is shared in the WHOLE set, resolved as codegen resolves it
  (the first live member of the name).
- **Layout.** A class of such a set is `[tag, its own members in has order,
  a shared one leaving a same-typed HOLE] padded to K | the set's shared
  fields in one order, a PAD where the class lacks one | set words`. The
  prefix keeps every width, so every blind cast that relied on two classes
  agreeing by has-index still does (the exception classes do: re_* broke
  when shared fields were put first). K is one size for the set: C emits
  the prefix in `union { struct {...}; char __pyc_pfx[K]; }` and asserts
  `offsetof(__pyc_shared) == K`; LLVM pads with `[n x i8]` from
  `DataLayout`. A shared field's issues/219 set bit is the set's base plus
  its place in the region.
- **Check.** `cg_layout_mismatch` compares a shared field from K, and
  refuses a read whose peer holds a hole or pad there ("member moved to a
  shared position"). It also closed a latent hole: the old check compared
  only widths, so reading `Color.e43` (`__pyc_class_name__`) from a `Shape`,
  whose `e43` is `_value_`, passed because both are 8 bytes.

One FA path had to be narrowed on the way: the field-WRITE backtrack (1
above) fired on softrender's int/float residue (ifa/156), split its writers
by class and lost the permitted numeric coercion (compile failure, sweep
`check__default__ad050d8f+153df6d7`). It now applies only when the
violating union holds two or more classes.

Results: `make test` 658/0/15 with the hoist off, corpus check sweep
identical to the baseline program for program
(`check__default__ad050d8f+2e7abf4f` vs `check__default__9e5ebb01+60f0f3fc`), and
`truth_test_subclass_union` (ifa/213, the same disagreement) passes on both
backends and is closed. With the hoist on, 11 of the 19 now pass on both
backends: `receiver_union_correlated_field`, `enum_basic`,
`list_mul_element_cross_contamination`, `constant_value_isinstance`,
`defaultdict_eq`, `dict_of_mapping`, `logging_basic`, `logging_defaults`,
`logging_handlers`, `logging_caller_location`, `ctypes_pointers`.
Left: `enum_init_methods` (the self-sustaining element merge), `dict_subclass`,
`collections_dict_subclasses`, `collections_more`, `ctypes_struct` (FA
violations), `pathlib_pure` (a layout refusal still to read), and
`array_float_typecodes`, `namedtuple`, which fail silently.

## The hoist on the corpus (2026-12-08)

`./corpus_sweep.sh -m check -e PYC_HOISTCONF=1` at `508e9f8b`
(`check__PYC_HOISTCONF_1__508e9f8b` against
`check__default__ad050d8f+2e7abf4f`, the same compiler with the hoist off):

- every verdict identical: 77 compile, 0 run failures, only `othello2`
  differs from CPython (as in the baseline), warnings 22 in both;
- EntrySets fall in 71 of 77 programs, 36,873 -> 36,438 in total
  (`richards` 235 -> 218, `tarsalzp` 479 -> 446, `msp_ss` 1082 -> 1057,
  `rdb` 1198 -> 1179); CreationSets 152,457 -> 152,314 (`tarsalzp`
  2169 -> 2074, `pygmy` 1580 -> 1543); container CreationSets unchanged;
- summed compile wall time 1467 s -> 1310 s, `othello3` 348 s -> 249 s
  (parallel sweep timings, so indicative).

So the corpus raises no failure the suite has not: the hoist's blockers to
becoming the default are the 8 suite tests above.

## `enum_init_methods`: the self-sustaining merge, first attempt (2026-12-08)

Mechanism, measured with the hoist on:

- The violation is a correlated field read: `x._value_` is int, str or
  tuple by enum class, read where `x` is `{Planet, Size, Mode}`. It stops
  at its receiver (`imprecisions.set_add(v->av->container)`), a loop
  variable fed by a list element, where a split does nothing.
- That element union forms at `list.append`'s `x` (and `dict.__setitem__`'s
  `value`, from `cls.__members__[name] = m`): one contour for every enum
  class, because the classes share `Enum` and the hoist no longer splits
  them. Every `append` therefore writes the whole union, route 4 sees one
  assign set (`KEY sets=1`) over the six class-body lists, and declines.
  Before the hoist, stage 0 split `append` by `x` and route 4 partitioned.

Tried (not kept, code reverted to `4019d1c4`):

1. Walk the receiver's class union back to the formal where it forms and
   hand it to stage 5. It finds `append`'s `x` and `__setitem__`'s `value`
   (violations 30 -> 25), but stage 5's two-group split separates one more
   class per pass, the new contours keep in-edges from the other classes
   (`es=270`, filtered to `Size`, still receives `Planet` and `Mode`), and
   the per-Var attempt cap (issue 033 D6) excludes `x` before the classes
   are apart.
2. The same walk recording a per-class partition at binding
   (`record_class_partition`, the visitor's mechanism). It partitions
   `dict.__setitem__` by `value` on pass 8, after which
   `repair_filtered_edge_coverage` reports work on every pass with no new
   contours, to the pass limit (101).

What that says: the demand and its confluence are right (a correlated read
on an element whose union forms at a shared container method's formal);
the missing piece is a split of a BUILTIN container method by its value's
class that binds every edge in one step and converges. Next: find what
`repair_filtered_edge_coverage` repairs every pass after (2) -- likely the
dict's internal stores, which the class partition's homes do not cover.

### Second attempt: the coverage-repair loop (2026-12-08)

Attempt 2 reapplied (walk the receiver's class union to the formal where it
forms, `record_class_partition` there). The loop to the pass limit was three
defects in the class-partition machinery, none specific to enums:

1. `repair_filtered_edge_coverage`'s class branch set `repaired = 1` for
   every uncovered CreationSet, including ones whose class contour already
   had the edge: a claim of progress with nothing done, on every pass.
2. `route_new_classes` counted an edge to a contour holding SEVERAL classes
   as covering. An edge bound before the partition was recorded (all four
   `__pyc_enum_add__` -> `__setitem__` edges, on es=131 with the whole
   union) therefore never moved; the merged contour the partition exists
   to undo kept its callers. Fix: only a single-class contour covers, and
   the edge itself moves to its first class's contour.
3. `route_by_class` copied the edge to every class contour each time it
   bound it. A stage-0 split of a partitioned contour unbinds all its
   edges, including the earlier copies, and each one was fanned out again:
   `append` bindings per pass went 31, 88, 374, 1688, 7682, and a pass took
   minutes. Fix: reuse a sibling edge at the same call already bound to that
   class's contour.

With all three fixed, both partitions land (`dict.__setitem__` by `value`
on pass 8, `list.append` by `x` on pass 12) and violations fall 30 -> 25,
but the run still ends at the pass limit with stage 0 minting one `append`
contour every other pass, and route 4 still sees ONE assign set over the
members-list CreationSet (cs=2020, `KEY sets=1`). The per-class `append`
contours each receive, besides their own class's `__pyc_enum_add__` edge,
edges whose receiver is `list#2020|list#2411` and whose value is the whole
union: from `dict.__setitem__` (the `__members__` dicts, one CreationSet
for every enum class, whose internal lists join cs=2020) and from es=76.
So the members lists still meet through the `__members__` dicts' shared
CreationSet (cs=2021, `defs=3`, declined as one group): that is the next
confluence to examine, and the reason a per-class split of the methods
alone does not separate them.

(The three fixes were first kept as an out-of-tree patch at `39413e59`.)

### Fixed (2026-12-09)

The `__members__` dicts were NOT the blocker; the next look showed why the
violation stage never ran again. After the two partitions, stage 0 split
the Planet `append` contour on its receiver (`list#2020|list#2411`) every
other pass, and `route_new_classes` moved the edge straight back: fix (2)
read the stage-0 product's missing class filter as "holds several classes",
though the edge brings `Planet` only. With the cascade gate holding the
violation stage behind stage 0, nothing below it ran. A fourth fix: an
edge that brings a single class is left where it is. Then the analysis
converges in 26 passes with no violations, and `enum_init_methods` matches
CPython on both backends with the hoist on. (The default run does not
separate these contours either: the three member lists share one
CreationSet there too. It never needs to, because stage 0 splits the
readers.)

Landed: the class-union walk to the forming formal
(`backtrack_class_union`, partitioning at binding) and the four
class-partition fixes. With the hoist on, 12 of the 19 pass on both backends
(was 11). `make test` 658/0/15; the corpus check sweeps are identical to
their baselines program for program, hoist off
(`check__default__6123aa08+40d9b435`) and on
(`check__PYC_HOISTCONF_1__6123aa08+40d9b435`).

Still failing with the hoist on: `dict_subclass`,
`collections_dict_subclasses`, `collections_more`, `ctypes_struct`,
`pathlib_pure`, `array_float_typecodes`, `namedtuple`.

## `dict_subclass` under the hoist (2026-12-09)

Mechanism: `dict` (the `__pyc__` class, not flagged builtin) is the user
ancestor `Cnt`, `Logged` and `Shown` share, so the hoist keeps every dict
method on one contour for `{dict, Cnt, Logged, Shown}`, `dict.__init__`
included. `self._keys = []` therefore has ONE creation point for every
dict class (cs=2028, cs=2065), and `Shown`'s int keys meet the others' str
keys in its element: 177 violations at convergence. Route 4 declines a
single creation point, and its factory climb splits by call site, not by
the class that merged them.

Fix: when route 4 declines a DEMANDED CreationSet with a single creation
point, and that point's contour has a formal holding a union the hoist kept
(`union_shares_user_ancestor`), that formal is partitioned by class
(`record_class_partition`). Each class then has its own creation point.
`dict_subclass` converges with no violations and matches CPython on both
backends.

Two restrictions, each measured:

- Only under the hoist. With it off, stage 0 already splits these
  formals, and a class partition fights stage 0's own split by another
  argument: on `logging_handlers`, stage 0 splits a class-partitioned
  `callHandlers` contour by `record`, `route_by_class` returns each edge to
  its class contour (`class_home` ignores the other positions), and the
  edges multiply to the pass limit (`logging_handlers`,
  `logging_caller_location`, `ast_bridge` failed `make test`). That
  conflict between class routing and a split on another position is a real
  defect, still open.
- Not for a closure CreationSet. A bound method created in a hoisted
  method carries the hoisted `self`, which is the polymorphism the hoist
  keeps. Splitting on it regressed `enum_basic` and both `logging` tests
  under the hoist; it also made `array_float_typecodes`, `ctypes_struct`,
  `namedtuple` and `pathlib_pure` pass, which is a lead for those four.

Also fixed: `route_new_classes` now leaves an edge where it is when its
contour already holds one class at that position (the previous "the edge
brings one class" test kept `dict.__init__`'s single-class edges on the
contour holding all four classes), and skips an edge
`reroute_uncovered_edges` has just detached (a null `e->to`, which crashed
`collections_more`).

Results: with the hoist on, 13 of the 19 pass on both backends (adds
`dict_subclass`). `make test` 658/0/15. Corpus check sweeps: hoist off
identical to `check__default__6123aa08+40d9b435`; hoist on, every verdict
unchanged, EntrySets +2 to +4 in three programs (`richards` 218 -> 222:
`__new__` partitioned by class for the `Task` subclasses' instances).

Still failing with the hoist on: `collections_dict_subclasses` ('self'
holds `{list, int64}`), `collections_more` (`int64|str` in
`collections/__init__.py`), `ctypes_struct`, `pathlib_pure`,
`array_float_typecodes`, `namedtuple`.

## The class-routing conflict with stage 0 (2026-12-09)

`route_by_class` ran first in `make_entry_set`, also when a stage split
was rebinding an edge, and `class_home` keys only on the class. So a
stage-0 split of a class-partitioned contour on ANOTHER position
(`callHandlers` by `record`) returned every edge to its class's contour,
usually the one being split: the split never landed, stage 0 retried every
pass, and the edges multiplied to the pass limit.

Fixes:

- During a split, `route_by_class` steps aside for an edge that brings one
  class: split products copy the split contour's filters, the class filter
  included, so the edge keeps its class and the split lands. Only an edge
  bringing several classes is still fanned out.
- Copies an earlier fan-out made become duplicates once the argument
  narrows to one class, and each was then minted its own product
  (enum_init_methods: four identical `append` contours for one call, which
  codegen refused as undispatchable). A split now binds such an edge to a
  sibling at its own call whose contour's filters admit everything it
  brings (`edge_fits_filters`).
- The single-creation-point partition looks at the receiver only. On
  `ast_bridge` it partitioned the AST nodes' child formals too.

Forced on without the hoist, the single-creation-point partition now
leaves `logging_handlers` and `logging_caller_location` clean. `ast_bridge`
converges steadily (violations 7 -> 1, no oscillation) but goes from 47 s
to over 900 s: about 40 AST classes share `__new__`, and stage 0 already
splits those receivers in that mode. So it stays scoped to the hoist, now
for cost and redundancy rather than the conflict.

Results: with the hoist on, 13 of the 19 pass on both backends.
`make test` 658/0/15. Corpus check sweeps: hoist off identical to
`check__default__9492e22b+216c5764`; hoist on, every verdict unchanged,
`richards` 222 -> 218 and `path_tracing` 278 -> 276 EntrySets
(`check__PYC_HOISTCONF_1__1683507a+1da0290e`).

## The bound-method four (2026-12-09)

`dict_subclass`'s partition, applied to closures too, made
`array_float_typecodes`, `ctypes_struct`, `namedtuple` and `pathlib_pure`
pass, but broke `enum_basic` and the `logging` tests. With the hoist on,
three of the four fail in codegen, not in the analysis: a dispatch with no
run-time arm. A dispatch that cannot resolve statically is a demand.

**`namedtuple` (fixed).** `Point` and `Point3` (a `typing.NamedTuple` and
its subclass) specialize `tuple`, so they carry no class tag
(`cg_has_classtag`), and the hoist kept `__str__`'s `self = {Point,
Point3}`: nothing at run time chooses between their `__repr__`s. A hoisted
union is dispatched by tag, so `union_shares_user_ancestor` now requires
every class to carry one. It calls codegen's own test (`repr.h`, already
included by `fa.cc`) rather than restating it.

**`array_float_typecodes` (diagnosed).** `list.__str__` es=145 receives
float lists and an int list (`list#2123`) and refuses `self[k]` between two
`list.__getitem__` contours. Upstream, the hoist keeps
`{_floatarray, array}` merged (`_floatarray` subclasses `array`). The
correlated-field exemption should stop that: an `array` holds an int list,
a `_floatarray` a float list. It does not fire, because it compares field
types AFTER the merge, and the hoisted methods give both classes' list
field every list. The same self-sustaining shape as `enum_init_methods`:
the merge hides the difference that should forbid it. Excluded by
experiment: the exception unions the hoist keeps (`PYC_X_NONIL`), and the
single-creation-point partition (does not fire here).

**`array_float_typecodes` (fixed, 2026-12-09).** The diagnosis above was
wrong about why: the per-class field types DID differ (`a.data` is
`list#2123` for `array`, `list#1991` for `_floatarray`) and the check saw
it. Two defects kept the exemption from reaching the confluence:

- it recorded the FORMAL (`receiver_formal`), but stage 0 asks about the
  SSU copies of it inside the contour (`_repr`'s `a` is renamed at each
  definition), so the lookup never matched; it now asks about the formal
  a confluence comes from;
- the union does not form at `_repr`'s `a`: `array.__str__(self)` brings
  all of it in one edge, so `_repr` cannot be split per class. The
  exemption now walks back from the correlated formal through every
  predecessor that brings the whole union, and exempts each formal it
  reaches (`__str__`'s `self`).

This also fixed `collections_more`.

**`pathlib_pure`** (`__new__` dispatch over `{PurePath, MyPath}` with no
arm, and on LLVM a layout refusal) and **`ctypes_struct`** (an FA type
error on an FFI pointer argument) are not yet examined.

Results: with the hoist on, 14 of the 19 pass on both backends.
`make test` 658/0/15. Corpus check sweeps identical to their baselines,
hoist off (`check__default__a168e814+6d24f780`) and on
(`check__PYC_HOISTCONF_1__a168e814+6d24f780`).

**`pathlib_pure` (fixed, 2026-12-09).** Three defects, one in the
analysis and two in codegen:

- **A method whose result differs by class.** `with_segments` calls
  `self.__pyc_class__()(*segs)`: each class answers with its own class
  object, which carries no tag, so the hoisted call on the result has no
  run-time arm (`the dispatch of '__new__' has no arm`). The
  correlated-field exemption only looked at fields. It now also exempts
  the receiver of a call whose targets return different types by class,
  when those results are not themselves tagged classes or None (the
  method counterpart of the field read). The same backward walk then
  reaches the formals that bring the whole union in. Without this, the
  `__new__` failure returns even with the two codegen fixes below.
- **A class-tag arm's cast was checked against the whole union.** In
  `MyPath`'s arm, the layout contract asked whether `PurePath` could be
  read as `MyPath` at the slot (`'PurePath' is blind-cast to 'MyPath' ...
  member width differs at e85`), because `cg_cast_members` keeps every
  union member that has a member of that name. An arm runs only on
  objects of its tag family, so `cg_note_arm_cast` now records only those
  members (C and LLVM).
- **The constructor and the dispatch chose different slots.** `MyPath`
  carries `__pyc_class_name__` twice: the inherited slot e65, untyped in
  `MyPath`, and its own override's e113, typed. The constructor stored the
  override into the first live member of that name (e65). The tag arm
  took the first one with a function type (e113) and called through
  NULL. Four copies of this lookup now call one function,
  `cg_method_slot`: the function-typed member, else the first live one.

This also fixed `collections_dict_subclasses`.

After the `array_float_typecodes` fix: 16 of the 19 pass on both backends
(still failing: `ctypes_struct`, `pathlib_pure`,
`collections_dict_subclasses`). `make test` 658/0/15. Corpus check sweeps:
hoist off identical (`check__default__274590eb+b57a868e`); hoist on,
every verdict unchanged, `richards` 218 -> 221 EntrySets
(`check__PYC_HOISTCONF_1__274590eb+b57a868e`).

After the `pathlib_pure` fix: 18 of the 19 pass on both backends; only
`ctypes_struct` fails. `make test` 658/0/15. Corpus check sweeps identical
to the previous ones, hoist off (`check__default__a066b073+1fabdd08`) and
on (`check__PYC_HOISTCONF_1__a066b073+1fabdd08`).

**`ctypes_struct` (fixed, 2026-12-09).** `pointer(x)` is
`x.__pyc_ffi_pointer__()`. The hoist kept `x = {Point, TM}` (both
Structures), and each class returns its own pointer class, so
`{P_Point, P_TM}` reached `libc.timegm`, whose `argtypes` accepts one
(`illegal call argument type`). That violation is the demand. The
backtrack from it went through `pointer`'s contour but acted only on a
field load, a field write, or a formal that forms the offending union, and
none of those is here. It now also stops at a CALL whose targets return
different parts of the offending union, and backtracks the receiver it
dispatched on (`backtrack_class_union`): the class partition lands on
`pointer`'s `x` (`[viol-callbt]`, `[viol-classbt]` under `IFA_DBG_VIOL`).

All 19 now pass on both backends with the hoist on. `make test`
658/0/15. Corpus check sweeps identical to the previous ones, hoist off
(`check__default__8c95a691+1b2d205c`) and on
(`check__PYC_HOISTCONF_1__8c95a691+1b2d205c`).

## The hoist is the default (2026-12-09)

`PYC_HOISTCONF` is deleted: stage 0 declines a related-class confluence
in every compile.

One more defect surfaced in the full suite, which the hoist-on runs had
not covered. `ast_bridge` ran past its 300 s cap: FA took about 1435 s, and
the program compiles in 48 s with the single-creation-point partition off.
That partition chose "the receiver" by position (the first positional
formal), and ast's synthesized `__new__` has no self. Its first formal is
the node's first field (`BoolOp`'s `op`, `{And, Or}`; `AnnAssign`'s
target, every expression class), so the partition split `__new__` once
per node class, by a child value. It now partitions only the formal that
is the method's own `self` (`Sym::self`): `ast_bridge` compiles in 49 s,
and `dict_subclass`, the case it exists for, still passes.

Results:

- the 19: all pass on both backends in default mode;
- `make test` 658/0/15;
- corpus check sweep `check__default__0486d155+9902e2f4`: every verdict
  matches both the hoist-on sweep and the old default. Against the old
  default it has 432 fewer EntrySets (36,873 -> 36,441) and 143 fewer
  CreationSets (152,457 -> 152,314); against the hoist-on sweep, 1 fewer
  EntrySet.

**The ast.py visitor, re-measured** (`--strict`, both backends). Neither
program compiled at first, though neither failed by running out of time:

- the `Counter` program failed in 23 s with issues/219's `the attribute
  name is not known at compile time` at `visit`'s
  `getattr(self, "visit_" + node.__class__.__name__)`;
- the `ast.walk` program (`isinstance(node.value, str)` over every node)
  fails in 20 s with `field type mismatch reading a union receiver's
  'value' field (ifa/206)`.

### The `Counter` visitor compiles (2026-12-09)

The analysis was not wrong; the stall guard stopped it early. With
`IFA_STALL_LIMIT=400 IFA_NONIMPROVE_LIMIT=400` FA converged at pass 59 with
0 violations, and the program printed `4` on both backends. By default the
guard stopped at pass 51 with 31 violations. Those included `visit`
contours each holding one class but still typing `method` as the generic
`str`, because they were made in the last passes and never settled.

The per-pass trace shows WAVES. Violations fall to a plateau (3 at passes
7-10), a split acts on them, and the next wave reaches code the analysis
had not seen: 66 functions never reached before at pass 11 (violations 3
-> 1054), 2 more at pass 39. The guard measured every later pass against
the pass-7 best of 3, so all of them counted as non-improving, and the
counter reached its limit of 32. A violation count compares only across
passes over the same code. The guard's baseline now restarts when a pass
reaches a function for the first time, which is bounded by the number of
functions.

Result: the `Counter` program compiles under `--strict` in 32 s by default
and prints CPython's `4` on both backends. `make test` 658/0/15; corpus
check sweep `check__default__0486d155+3106fd6a` identical to
`check__default__0486d155+9902e2f4`.

### `ast.walk` with a Constant's value: still open

Reading `node.value` inline over the whole walk is a genuine mixed-basic
union on one loop variable (`str`, `int`, `float`, ... in the same `node`),
and `--strict` refuses it. The issue's verification form reads it through
a function, `kind(node)`. That also fails (64 s C, 169 s LLVM; `field type
mismatch reading a union receiver's 'value' field (ifa/206)`):

- The correlated-field exemption does reach `kind`'s `node` from pass 13
  (`value` is `str` in one Constant CreationSet and `int64` in another),
  so it is no longer hoisted. But `kind(node)` has one call site, in a
  loop, so one edge brings all 121 types and stage 0 has nothing to split.
- The run hits the pass cap (pass 103), with plateaus at 3, 166 and 28
  violations lasting 15-40 passes each. The stall guard never counts them:
  a backtrack nominates on almost every pass, and ifa/152's rule ("a pass
  following a BACKTRACK nomination is still settling") suspends the
  non-improving count. A backtrack that repeats the same nomination on a
  plateau is futile, yet it holds the guard off indefinitely. That is the
  next defect to fix here, separate from the Constant's value split.

### A repeating backtrack no longer suspends the guard (2026-12-09)

ifa/152 exempts a pass that follows a backtrack nomination from the
non-improving count. Two attempts:

- **Count only a CreationSet's first nomination: wrong.** `walkfn` then
  stopped at pass 61, but `collections_dict_subclasses` regressed (`mixed
  basic types ( list int64 str )`). It re-nominates the same ~7
  CreationSets every pass while its violations drift (697 -> 750) and then
  fall to 0 at pass 45; without the grace the re-deriving counter tripped
  at pass 33. A repeat is not futile in itself. (Its corpus sweep,
  `check__default__d5e9d6e6+3ef63049`: verdicts unchanged, `softrender`
  912 -> 828 EntrySets, stopped earlier.)
- **Same nominations as the previous pass AND the same count: misses
  cycles.** On `walkfn`'s plateaus the nominations alternate between two
  sets (2 and 5 CreationSets, or 3 and 4) with the count unchanged, so
  the test held only every other pass and the run still reached the cap.

The rule that landed: while the violation count has not moved, a pass
keeps the grace only if it nominates a CreationSet not already nominated
on that plateau (`bt_noms_plateau`, cleared whenever the count changes).
`walkfn` now stops at pass 72 on its 166-violation plateau (28.7 s, was the
pass cap at 103, 64 s); `collections_dict_subclasses` converges at pass 48
and matches; the `Counter` program is unchanged (pass 59, prints 4).
`make test` 658/0/15; corpus check sweep `check__default__d5e9d6e6+01d3955e`
identical to `check__default__0486d155+3106fd6a`.

`walkfn` itself is still open: the guard now reports it promptly, but its
analysis does plateau. The Constant's value over the whole walk is the
remaining problem.

## Same family: a Constant's value read through `ast.walk`

```python
for node in ast.walk(tree):
    if isinstance(node, ast.Constant) and isinstance(node.value, str): ...
```

```
warning: field 'value' has no single representation: cannot store a
'_CG_float64' into a '_CG_any'
```

Through a function whose formal holds only Constants
(`kind(node)` in `tests/ast_bridge.py`), closed/224's backtrack splits it
per Constant CreationSet and it compiles. Over the whole `walk`, the formal
or local holds every node class plus six Constant CreationSets, and it is
again a two-group peel over a large union.

## Verification

- The `Counter` program above, and the same program with `kind` applied to
  every node `ast.walk` yields, compile under `--strict` and print CPython's
  answer.
- `tests/getattr_computed_visitor.py` and `make test` unchanged.
- A corpus `check` sweep shows no verdict change.
