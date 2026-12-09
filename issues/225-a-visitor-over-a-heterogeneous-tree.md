# 225 — a recursive visitor over a heterogeneous tree does not converge

**Status:** open, filed 2026-12-08 for
[196](196-compiling-shedskin-with-pyc.md) Step 4. It does not block the ast
bridge (Step 2): `parse`, `dump`, `walk`, `iter_child_nodes` and
`get_docstring` compile and match CPython (`tests/ast_bridge.py`). It does
block shedskin itself, whose every pass is an `ast_utils.BaseNodeVisitor`
subclass.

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
