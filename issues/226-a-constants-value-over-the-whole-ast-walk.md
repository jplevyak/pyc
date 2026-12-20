# 226 — a Constant's value read over the whole `ast.walk`

**Status:** open, filed 2026-12-09 from
[closed/225](closed/225-a-visitor-over-a-heterogeneous-tree.md), whose
"Same family" section first recorded it. It is for
[196](196-compiling-shedskin-with-pyc.md) Step 4, but it is not yet known
to block shedskin: measure a real shedskin pass first, and take this up if
that pass needs it.

## Symptom

A function that reads a Constant's `value`, applied to every node
`ast.walk` yields (`--strict`, both backends):

```python
import ast

def kind(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return "s"
        if isinstance(node.value, (int, float)):
            return "n"
    return ""

tree = ast.parse("x = 'a'\ny = 1.5\nz = f(2, 'b')\n")
for node in ast.walk(tree):
    k = kind(node)            # CPython, the non-empty ones: s n n s
```

```
field type mismatch reading a union receiver's 'value' field (ifa/206)
```

(Since e0741a04 the stall guard stops this run at pass 72, about 29 s.
Before that it ran to the 100-pass cap.)

Through a function whose formal holds ONLY Constants (`kind` in
`tests/ast_bridge.py`), [closed/224](closed/224-an-undecidable-isinstance-is-not-a-demand.md)'s
backtrack splits the formal per Constant CreationSet and it compiles. Over
the whole walk, the formal holds every node class as well.

## What is known (measured 2026-12-09)

- **The demand is real.** The `.value` read is on a union of Constant
  CreationSets whose `value` fields differ: `str` in one, `int64` in
  another. `receiver_reads_correlated_field` sees it from pass 13 and
  exempts `kind`'s `node` from the stage-0 hoist.
- **Stage 0 cannot act on it.** `kind(node)` has one call site, in a loop
  in `__main__`, so ONE edge brings all 121 types (every node class plus
  the Constant CreationSets). A confluence split needs edges that bring
  different types.
- **A by-class partition cannot act on it either.** Every Constant
  CreationSet is the same class, so `record_class_partition` gives them all
  one contour.
- **The analysis plateaus.** Violations sit at 3, 166 and 28 for 15-40
  passes each; stage 0 and route 4 make small splits that settle nothing.

## The likely fix

Generalize closed/224's backtrack from "the formal holds only Constants"
to a large mixed union. Partition the formal at binding by CreationSet,
within the class the demand names: each Constant CreationSet gets its own
contour, and the other node classes stay together, hoisted. The demand
(the irrepresentable read) decides WHETHER to split. The CreationSets
of the class it reads only decide WHICH parts. Splitting all 121 types
would be structural, not demand-driven.

## Not a bug: the inline read

```python
for node in ast.walk(tree):
    if isinstance(node, ast.Constant) and isinstance(node.value, str): ...
```

Here `node.value` really is `str`, `int`, `float`, ... in one variable over
the loop, and nothing can split a loop local in `__main__`. `--strict`
refuses it (`field 'value' has no single representation`). That refusal is
correct; a program that needs this form must go through a function.

## Verification

- The `kind`-over-`walk` program above compiles under `--strict` and
  prints CPython's answer on both backends.
- `tests/ast_bridge.py` and the `Counter` visitor in closed/225 unchanged;
  `make test`; a corpus `check` sweep with no verdict change.

## Measured on shedskin (2026-12-17): `_docstring` is not the source

With `PYC_BOUNDSITE=1 PYC_CONSTSITE=1` (ifa/221, ifa/223) and
`IFA_NONIMPROVE_LIMIT=200`, the computed visitor name folds at pass 55 and
shedskin's code generator (`cpp.py`, about 1,500 functions) is reached for
the first time at pass 56. Violations go 22 -> 17,002 on that pass's flow,
then 40,222 after the frontend's repair passes, mostly BOXING. TYPE_CONFL
splits at 28,509 confluences and mints 3,162 EntrySets, and pass 57 runs
out of a 20.7 GB heap.

`PYC_DBG_SCALARFIRST=56,4` (the first AVars to cross four scalar types)
listed `Constant._docstring` first:

```python
def _docstring(self):
    if isinstance(self.value, str):
        return self.value
    return None
```

`isinstance` narrows a local, not a second field read, so the return can be
every Constant's value type. **That was a wrong lead, measured dead.** A
workaround reading the field once into a local (`v = self.value`) changed
nothing: 16,981 violations on the same flow, 3,165 EntrySets minted, the
same OOM. It was reverted. The probe had only caught the moment one more
scalar joined a union that was already wide. `PYC_DBG_WIDEUNION` (every
shedskin line holding three or more scalar types after that flow, 4,291
lines) shows the source is upstream: `module_cpp`'s `node: ast.Module`
(`cpp.py:578`), the visitor's `node` (`ast_utils.py:160`) and `graph.py`'s
visitor methods all hold `{bool, int, str, None, float, bytes, list, set,
RootLogger, _EllipsisType, ...}`, and a shared library generator contour
(`__pyc_bind__`, a 58-type `sample`) carries it. `PYC_DBG_WIDEFIRST`
(the first values to form the mix, in order) then named the source: the
start-merged list CreationSet `cs=24601`, which every newly reached list
creation point joins. That is not this issue; it is
[196](196-compiling-shedskin-with-pyc.md)'s surge (2026-12-15 and
2026-12-17 entries), where the rest of the measurement is.

**Why the code generator was reached at all (2026-12-17).** `phase1.py`
never calls `translate()` under CPython. It was reached because
`shedskin/driver.py` ends with `if __name__ == "__main__": main()` and pyc
did not fold that guard in an imported module: string equality of two
constants is never folded
([ifa/224](../ifa/issues/224-FA-equality-of-two-constant-strings-is-never-folded.md)).
A frontend fold of `__name__` comparisons now removes that path; the
measurements above are of code CPython does not run from `phase1.py`,
though `translate()` will need them.

`tests/ast_docstring_mixed_constants.py` stays as coverage of
`get_docstring` over mixed constants (`--strict`; it compiled before the
workaround too).

**Two general defects found on the way, to fix before closing this issue:**

1. **A field read is not narrowed by an `isinstance` on the same field.**
   `if isinstance(self.value, str): return self.value` should give `str`
   when nothing can write `self.value` between the test and the read, as
   it does for a local. Absent that, the precision depends on the receiver
   having been split first.
2. **TYPE_CONFL splits downstream of a union's source.** On a pass that
   first reaches code, a union from one source meets other types at
   thousands of confluences, and the highest stage splits every one before
   any demand acts at the source. The downstream splits are knock-ons, and
   they cost the heap.

## The deepcopy repros (2026-12-19)

shedskin deep-copies AST nodes, and that is where the Constant errors of
196's 2026-12-19 run on machine `b` come from. They are a dispatch over
receivers, not this issue's `.value` read, but they have the same root:
Constant CreationSets that differ only by `value`'s type, met in one
contour. Two repros, local, with no flags:

```python
# d.py
import ast, copy
tree = ast.parse("def f(x):\n    y = [i * 2 for i in x if i]\n"
                 "    return (y, 'a', 1.5, None, b'z', ...)\n")
c = copy.deepcopy(tree.body[0])
print(type(c).__name__, len(c.body))      # CPython: FunctionDef 2
```

`t.py` is `d.py` plus comparing `ast.dump` of the original and the copy,
and `copy.deepcopy(tree)`. The mechanism and the numbers are in
[196](196-compiling-shedskin-with-pyc.md) ("The deepcopy errors reduced
to a repro"). In short: the per-class `__deepcopy__` makes a fresh copy
CreationSet in each contour. A contour still shared by several Constants
makes a copy whose `value` is their union, and closed/224's two-part split
keeps re-making such copies. With routing for late CreationSets,
`d.py` gets 4 errors (0 with `PYC_BOUNDSITE=1`, which runs and prints
CPython's answer), and `t.py` 25 (16).

Verification for this issue now includes both repros: they compile under
`--strict` and print CPython's answer on both backends.

**Update (2026-12-19).** Both repros now compile and match CPython on both
backends, with a route 4 fix and a one-step per-receiver split, both
default since 2026-12-20. The measurements are in
[196](196-compiling-shedskin-with-pyc.md) items 4 and 5 of the deepcopy
entry. The `kind`-over-`walk` program at the top of this issue still fails
(2026-12-20: `field 'value' has no single representation`): one call edge
brings every node class, so it needs the by-CreationSet partition described
above. shedskin's ungated run now ends on this issue's shape (196).

## Fix (2026-12-20)

1. **The by-CreationSet partition, as planned above** (`fa.cc`,
   `backtrack_untagged`; `split_edges_named`). When the formal walk reaches
   a formal of several classes and two or more of the demand's feeders are
   CreationSets of one of them, each of those feeders gets its own contour
   and every other CreationSet stays in one rest contour. The one-class
   case is unchanged. The demand decides whether to split, and the feeders
   decide which parts. On the `kind`-over-`walk` program, pass 12 makes 4
   parts plus a rest of 116, and pass 15 makes 2 more.
2. **`isinstance(x, (A, B))` narrows.** The frontend lowers a class tuple
   to an or-chain of one-class tests (closed/224 item 2), and FA's branch
   narrowing recognized only a single test, so the tuple form narrowed
   nothing. `node.body[0]` under `isinstance(node, (ast.Module,
   ast.FunctionDef))` then indexed a Lambda's `body`. Now:
   - `isinstance_disjunction` recognizes the chain;
   - the operand is narrowed by a predicate (`RP_IsInstanceOfAny` /
     `RP_NotInstanceOfAny`, `AVar::restrict_pred_classes`), so it holds
     as CreationSets arrive;
   - a false side is narrowed only when every merge is `c if c else rest`
     (exact).
3. **A side the disjunction leaves empty is not walked.** Every test in
   the chain is a `bool`, so the chain's value is a `bool` even when every
   class the operand holds passes. `get_docstring`'s `raise` branch was
   therefore analysed with an emptied `node`, giving `'node' has no type`.
   The single-class test does not have this problem because it folds to a
   constant. With an exact disjunction, a side with nothing on it is not
   walked, and the operand's next type resumes the IF
   (`gates_narrowed_if`), as a condition's type does.

Not covered: an explicit `isinstance(x, A) or isinstance(x, B)` is lowered
differently (the `or` operator) and still narrows nothing.

Verified: the program at the top, `ast.get_docstring` over the walk, and a
plain-class version with the narrowed-away side reached
(`tests/ast_walk_constant_value.py`, `tests/ast_get_docstring_walk.py`,
`tests/isinstance_tuple_narrows.py`), all under `--strict` and matching
CPython 3.12 on both backends; `make test` (680 passed, 0 failed, both
backends).

**Corpus.** A first sweep (`check__default__479348ad+34f4c44e`) lost
`plcfrs`. Its `__eq__(self, other)` had `other` = `{None, ChartItem#1,
ChartItem#2}`, which the rule read as several classes, so it split `other`.
`x == y` over the union then had three `ChartItem.__eq__` contours to
choose between, and codegen refused it. The rule now needs two classes
besides None. After that, `check__default__479348ad+7b6a756e` is identical
on every column for all 77 programs to the last default sweep
(`check__default__0e53eb84+719f70a7`): no verdict, warning, or contour
count changed.
