# 278 — a call through a bound method used the wrong object, and a slot call the wrong return type

**Status:** fixed 2026-12-30, except the refusals under "Still refused". Reported by the langwb session.

## Symptom

Both were silent under `--strict`, on both backends.

```python
f = a.m if c > 0 else b.m      # a = A(1), b = A("x")
return f()                     # always called one object's m
```

```python
o = A(1) if c > 0 else A("x")
r = o.m()                      # m returns self.v + 1 for an int, else None
if r is None: ...              # never None: printed 2, 2 for 2, none
```

## Cause

1. **Analysis.** `get_AEdges` found a call's edge by callee, PNode and caller contour, and an edge records its
   arguments once. Two closures of one function at one call shared an edge, so the second one's captured values were
   dropped. Each closure now has its own edge (`AEdge::closure`), and two closures that lead a call to different
   versions are not equivalent (`determine_clones`). This part is the same as langwb's 5aadb586.
2. **Code generation.** A class-tag arm that calls through the method slot has one C function type. The planner checked
   that each slot held the right version, not that the versions are called alike, so a version returning None, or a
   float, was called as one returning an int. `ARM_SLOT` now also needs `same_slot_call`: the same live formals, and
   each formal and the result passed the same way. Otherwise each concrete type gets its own arm
   ([277](277-one-receiver-reaches-two-versions.md)).

## Measured

90 random programs that choose, store, wrap and pass bound methods, `--strict`, both backends: 39 matched CPython and
51 were wrong before; now 89 match, 1 is refused and none is wrong.

Tests: `bound_methods_of_differing_objects`, `method_versions_returning_none_or_int`.

## Still refused

- `functools.partial` over two bound methods, chosen at run time.
- Two closures that wrap one inner closure. An edge is named by the innermost closure only.
- A module-level list of bound methods beside a module-level list of objects: their elements merge.
- One object that reaches two versions ([277](277-one-receiver-reaches-two-versions.md)).
