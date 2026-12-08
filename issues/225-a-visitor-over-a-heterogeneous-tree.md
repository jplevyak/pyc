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
print(c.names)                   # CPython: 3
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
