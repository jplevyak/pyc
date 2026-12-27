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

## Verification

`tests/visitor_with_optional_argument.py` and `tests/visitor_without_generic_visit.py` match CPython
on both backends; both were refused before. Whether this is what stops shedskin is being measured
(226, run `main1`).
