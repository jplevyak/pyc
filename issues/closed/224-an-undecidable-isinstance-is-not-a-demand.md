# 224 — an `isinstance` codegen cannot decide is refused, not a demand

**Status:** closed 2026-12-08, the day it was filed, for
[196](../196-compiling-shedskin-with-pyc.md). Shedskin's reads of
`ast.Constant.value` (`isinstance(node.value, str)`, `(int, float)`,
`node.value is None`) now compile as written, so 196's Step 2 needs no
accessor sub-out for them. Working it found and fixed two older bugs in the
same primitive, both on the path shedskin takes: `isinstance` against a
tuple of classes was False for every value (a silent wrong answer), and a
run-time `isinstance` on an operand that may be None read None's class tag
(a segfault).

## Symptom

```python
class A:
    def __init__(self, v): self.value = v
def f(n):
    if isinstance(n.value, str):
        return 1
    return 0
xs = [A(1), A("s")]
print(f(xs[0]) + f(xs[1]))      # CPython: 1
```

pyc refused it at compile time:

```
codegen: isinstance(x, str) cannot be decided at run time: x is {int64, str},
and 'str' carries no class tag to test. pyc refuses it rather than fold the
test to False (issues/173)
```

The same function with `return len(n.value)` in the branch compiled
([223](223-dispatch-on-an-argument-every-clone-folded.md)): the `len` call
on `{int, str}` is an unresolvable dispatch, a demand, so route 4 split `A`
per value type and `f` per receiver CreationSet, and each contour's
`isinstance` folded. The `isinstance` alone raised no demand.

## Fix

**1. Two new demands, one backtrack** (`fa.cc`, the route-4 untagged
stage). AGENTS.md: a demand is something observing a distinction and
being unable to proceed. Both of these are:

- an `isinstance` whose operand holds members the class test accepts AND
  members it rejects, where an accepted one carries no class tag (exactly
  codegen's refusal condition in `cg_isinstance_tag_targets`);
- a field read (`P_prim_period`) whose result has no representation
  (`irrepresentable()`, or None beside a number), as
  `node.value is None` over Constants holding an int, a str, None, ... is.

Neither needed new splitting. 222's backtrack (a CreationSet whose content
holds two of the values, else the formal of one class that several of their
supplying CreationSets meet in, split per receiver CreationSet) was lifted
into a lambda, `backtrack_untagged`, and both demands call it. On the
reproducer the demand first names unsplit `A`, route 4 partitions it by
creation point, and on the next pass the walk reaches `f`'s formal `n`
through A's two CreationSets and splits it (`IFA_DBG_UNTAGGED=2` shows each
step).

The walk is seeded with the operand's CreationSets AND its direct
predecessors'. A member holding the literal `1` has that constant's
CreationSet, while the operand that read it has the type-level `int` one,
so seeding with the operand alone found no feeders.

**2. `isinstance` against a tuple of classes** (`python_ifa_build_if1.cc`,
`fa_prims.cc`, `codegen_common.cc`). `isinstance(1, (int, float))` was
False: the primitive tested the tuple's own sym as a class. Literal tuples
are now lowered to one send per class ORed together, nested tuples
flattened as CPython does, so each folds per contour like the one-class
form. A tuple held in a variable (`NUM = (int, float)`) is tested through
its elements by FA's fold and by codegen's run-time test, which both
backends now take from one helper, `cg_isinstance_plan`.

**3. A run-time `isinstance` on an operand that may be None**
(`cg_isinstance_plan`'s `guard_null`, `cg.cc`, `cg_emit_llvm.cc`). A global
`o` holding `{A, B, None}` compiled `isinstance(o, A)` to a read of the
tag word at `o`, and segfaulted on None. The tag compare is now guarded by
`o != NULL`; the LLVM backend branches around the load.

## Dead end, measured

The first version of the seeding matched the walk by TYPE: a value counted
when its type-level CreationSet was in the ambiguity set. It fixed the
reproducers and broke `sunfish`, which has no `isinstance` at all:

| arm | sunfish |
| --- | --- |
| 1cab988b | compiles, ess=983 css=4884 |
| type-matched walk, shared with 222's dispatch demand (`check__default__90178e10+897e62f0`) | ess=1309 css=8762, codegen refuses `search`'s dispatch |
| type-matched walk, the 224 demands only | `illegal call argument type 'pos'`, "program does not type" |
| seeded by value (landed) | compiles, identical counts |

Matching by type follows every int in the program: the feeders listed
tuples, ranges, `Entry` and `Position`, and the walk named their formals,
which the demand has nothing to do with. Seeding with the values that
actually reached the operand keeps the walk on exact CreationSet identity.

## Verification

- `tests/dispatch_on_folded_argument.py`, `tests/constant_value_isinstance.py`
  (shedskin's `is_str`/`is_num`/`is_none` over a list of nodes),
  `tests/isinstance_tuple_of_classes.py`,
  `tests/isinstance_operand_may_be_none.py`: `--strict`, CPython's output
  on both backends.
- `make test` green after `make clean` (a header changed): ifa 58/0,
  `test-ir` 0 failed in all 18 phases, 655 on both backends.
  One run timed out `collections_more` (60 s cap under load). Its compile is
  12.2 s with this change against 12.5 s for 90178e10 built in a worktree,
  and it passes alone on both backends.
- Corpus `check` (`check__default__90178e10+60cba375`): compile_fail 0,
  stdout_differs 1 (othello2, as before), cs/shapes 3071/882, identical to
  1cab988b. `tonyjpegdecoder`'s run hit the 120 s cap under load; alone it
  runs in 96.6 s, as it did in the previous sweep (100 s).
