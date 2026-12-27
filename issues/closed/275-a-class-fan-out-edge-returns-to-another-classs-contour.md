# 275 — a visitor called with and without an extra argument is refused

**Status:** closed 2026-12-27. Found 2026-12-27 looking for a small program that behaves as
shedskin does in [226](../226-a-constants-value-over-the-whole-ast-walk.md).

## Symptom

`tests/visitor_with_optional_argument.py`: a visitor whose `visit(self, node, *args)` calls
`getattr(self, "visit_" + node.__class__.__name__, None)(node, *args)`, used both as `v.visit(t)` and
`v.visit(t, f)`. Refused with "the attribute name is not known at compile time".

## Cause

The demand for a constant name partitions `visit` by the class of `node`
([225](225-a-visitor-over-a-heterogeneous-tree.md)), so a call on `{Num, Neg, Add}` has one edge per
class. Stage 1 (`TYPE_CONFL`) then splits Neg's contour by the `args` tuple. Rebinding that edge,
`route_by_class` looked at the call's whole argument, saw three classes, and fanned it out again: the
edge taken out of Neg's contour was bound to Num's. The next pass found Neg uncovered and added an edge.

So the split never landed, stage 1 reported progress on every pass, and the `VIOLATION` stage, which
separates the `str.__add__` contours that build the names, had no further turn.

## Fix

An edge taken out of a contour stands for the part of its argument that contour's filter accepts.
`route_by_class` narrows to it before asking whether several classes are left. With one class, the
split takes effect.

**That was half of it, and alone it was worse than the refusal.** Commit `0be1c2be` had only the
above. A call could still end with two contours for one class: a split that took some of its edges, or
a CreationSet of the class that came after a split. Every edge of a call has the call's own arguments,
so nothing but the class sets them apart. Codegen's class test (`poly_dispatch_class_plan`) refuses two
clones for one class, the call fell to the receiver's method slot, and the program ran the wrong one,
with the ifa/121 warning. No suite, corpus or random program had the shape.

`join_class_contours`, asked at quiescence with `route_new_classes`, keeps one contour per class at each
call of a class-partitioned function.

300 random visitors (3 to 6 classes; optional argument, override, generic visit, lists of nodes),
against CPython:

| | match | refused | wrong |
| --- | --- | --- | --- |
| both parts, C and LLVM | 270 | 30 | 0 |

Of the first 80 of them, on C, 37 matched and 43 were refused before 275; with `0be1c2be` alone 63
matched, 10 were refused and 7 were wrong.

## Not covered

The 30 refused ones. Some stop at the attribute name, some at `__iter__` on `kids`.

## Verification

`tests/visitor_with_optional_argument.py` and `tests/visitor_without_generic_visit.py` match CPython
on both backends; both were refused before. `tests/visitor_over_a_list.py`,
`visitor_override_over_lists.py`, `visitor_split_by_argument.py` and `visitor_late_nodes.py` are of
the second kind. Whether this is what stops shedskin is being measured
(226, run `main1`).
