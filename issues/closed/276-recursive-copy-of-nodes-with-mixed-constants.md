# 276 — a recursive copy of nodes whose field holds several types is refused

**Status:** closed 2026-12-29. Found the same day while looking for a small case
of [226](../226-a-constants-value-over-the-whole-ast-walk.md)'s `deepcopy` errors.

**The C backend refused these programs; the LLVM backend miscompiled them**, `--strict` included: they crashed,
printed nothing, or printed addresses as integers. The refusal was not reached there for a call whose only
candidates are versions of one plain function.

## Symptom

```python
import copy

class Node: pass
class Const(Node):
    def __init__(self, value): self.value = value
class Bin(Node):
    def __init__(self, left, right): self.left = left; self.right = right

def show(n):
    if isinstance(n, Const):
        v = n.value
        if isinstance(v, str): return "s" + v
        if isinstance(v, int): return "i" + str(v + 1)
        return "?"
    if isinstance(n, Bin): return show(n.left) + "+" + show(n.right)
    return ""

t = Bin(Const(1), Const("a"))
print(show(t))
print(show(copy.deepcopy(t)))
```

`codegen: the value 'show' does not decide which of its two versions this calls (issues/270)`, at the
recursive call.

## What is measured

- `deepcopy` is not needed: a hand-written recursive `dup` is refused the same way.
- It needs the copy, two types in `value`, and the recursive reader. Each of these compiles and matches
  CPython: no copy (also with constants nested both ways, or in one list); one type of constant; no
  recursion, `show(c.left)` and `show(c.right)` from the module.
- The analysis reports no error. `IFA_DBG_FUNES=show`: six contours of `show`, two for `Bin` (original and
  copy) and four for three CreationSets of `Const`. One recursive call passes `{Const#2059, Const#2079}`
  and has an edge to a contour for each.

## Cause

The analysis is right to keep the contours. Cloning and code generation then failed to use them, in several places:

1. `clone_body_key` (`ifa/analysis/clone.cc` calls it to ask whether two clones are the same program) numbered
   variables with `vnum.n + 1`. `Map::n` is the size of the hash table, not a count, so numbers repeated and
   depended on memory layout: two equal clones compared as different.
2. `determine_clones` gives two CreationSets distinct concrete types when they choose between callees. It compared
   the edges' `args`, but one call fanned out over its argument has the whole union on every edge. What each edge
   delivers is `filtered_args`.
3. The choice by an argument's class (`poly_dispatch_class_plan`) wanted disjoint clones. The analysis may bind a
   call to overlapping contours, and a clone's formal may hold types this call never passes.

## Fix

- A real counter in `clone_body_key`; `filtered_args` in `determine_clones`.
- `clone_for_arg_type` names the clone for each concrete type: the only one that takes it, else one analysed with
  every CreationSet of that type the call passes **and** all it passes in every other argument, else any when they
  are the same program. The tag plan (`cg_arg_dispatch_demand`) asks the same function. Leaving out "every other
  argument" chose `visit`'s clone by `self` and broke nine tests.
- Types the call never passes no longer block the choice.
- `poly_dispatch_refuse_one_value` is the [270](270-several-builtin-classes-in-one-variable.md) refusal, now
  shared, and LLVM calls it on its function-value route too.
- The C emitter casts a function's name where a formal wants a pointer.

Tests: `tests/recursive_copy_of_mixed_nodes.py`, `tests/copied_nodes_in_a_list.py`, both `--strict`.

## Checked

970/0 on both backends, 18 IR phases, 300 random visitors (270 right, 30 refused, none wrong, as before), the
77-program corpus sweep and the strict corpus comparison with no verdict changed. Over 76
of those programs (without othello3) generated code is 0.02% smaller and compile time is unchanged.

24 random programs with two arguments that matter and copies mixed in, `--strict`, both backends (48 runs): 20
match CPython (4 before), 28 refused (42 before), 0 wrong (2 before). The refusals are
[277](../277-one-receiver-reaches-two-versions.md).

## Why it matters

2026-12-29: in shedskin the analysis does not yet separate the copies ([226](../226-a-constants-value-over-the-whole-ast-walk.md)).
In small programs it does, and four of the shapes tried end here: `deepcopy` of nodes from a list, from a
nested tree, from a function returning one of several constants, and of nodes that already hold copies. So
separating them in shedskin would probably lead to this refusal next. The same programs without the copy
compile and match CPython.

