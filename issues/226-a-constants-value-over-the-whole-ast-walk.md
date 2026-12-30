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

**shedskin with this fix (machine `b`, 2026-12-20, `ungated4`:
`PYC_CSOWNER_DEFS1_UNGATED=1`, commit 5854641d).** Not converged: the
pass cap stopped it at pass 103 after 2 h 27 min (13 GB), with 1,007 errors
at 182 sites. Most are `illegal call argument (Constant Subscript)` into
node `__init__`s called from `__pyc__.py:2673`. Read the trajectory, not
the count:
- Violations fell to 132 by passes 72-80 (`ungated3`: 146).
- Stage 0 then went IDLE at pass 84, which `ungated3` never reached: it
  was still making 1-10 EntrySet splits a pass when its stall guard
  stopped it at pass 95. So `ungated3`'s 44 errors were a stall too, not a
  converged result.
- With stage 0 idle, the lower stages ran on shedskin for the first time:
  route 4 at pass 84 (+41 EntrySets, +68 CreationSets) and self-support
  splits at pass 86. Violations went 132 -> 248 -> 2,099 (pass 89), and
  stage 0 resumed at 9,000-16,000 confluences a pass until the cap.
Which split starts the cascade is not yet known. A run with
`IFA_DBG_UNTAGGED` and the route 4 trace from pass 84 on would name it.

**Temporary switches (2026-12-21, deleted the same day after the A/B and
the histogram run):** `PYC_T226_NONAMED=1` turned off the by-CreationSet
partition and `PYC_T226_NOANY=1` the isinstance-tuple narrowing, for three
shedskin runs on `b`: A (`NONAMED`), B (`NOANY`), C (`PYC_SELFSUPPORT=0`).
`fa.cc` is back to commit 5854641d on both machines.

**A/B result (2026-12-21, `b`, all with `PYC_CSOWNER_DEFS1_UNGATED=1`, pass
cap 103):**

| run | off | errors / sites | end |
| --- | --- | --- | --- |
| ungated3 | (before this fix) | 44 / 20 | stall, 146 violations |
| ungated4 | nothing | 1,007 / 182 | cascade from pass 89 |
| abA | by-CreationSet partition | 813 / 60 | cascade from pass 89 |
| abB | isinstance-tuple narrowing | 44 / 20 | stall, 146: identical to ungated3 |
| abC | self-support | 408 / 65 | cascade from pass 89 |

- The narrowing alone makes the difference. With it on, stage 0 converges
  at pass 84; with it off, shedskin runs exactly as before.
- The partition has no effect on shedskin by itself: abB, which has it
  on, equals ungated3.
- Self-support is not the trigger. Without it the cascade still comes
  (smaller).

So the narrowing did not cause the cascade. It removed the stall that had
kept the lower stages from ever running on shedskin, and the cascade is in
what they do on their first pass (pass 84: the untagged backtrack's splits,
route 4's `__new__` / `append` splits, and the `set` backtracks).

**Violation histogram (2026-12-21, `b`, run `vhist`: ungated4's settings
plus `IFA_DBG_VIOLHIST`, `IFA_DBG_UNTAGGED`, `IFA_DBG_CSDEFSPLIT`).** It
reproduced ungated4 pass for pass. The cascade has two steps, each caused
by one pass's actions. Kinds: `SEND_ARGUMENT` (k1), `NOTYPE` (k5).

| pass analysed | violations | change | caused by the previous pass's |
| --- | --- | --- | --- |
| 84 | 132 | | |
| 85 | 248 | +115 `SEND_ARGUMENT` on CreationSet-level anonymous vars, +7 in `__deepcopy__` | lower stages, pass 84: untagged splits + route 4 (+41 ES, +68 CS) |
| 86-88 | 266, 262, 262 | flat | self-support (+33 / +32 ES), route 4 |
| 89 | 2,099 | `NOTYPE` 59 -> 1,231 (`visit`, `smart_lookup_var`, `__ne__`, `__eq__`, `local_assignments`, `__add__`), `SEND_ARGUMENT` 142 -> 764 | stage 0, pass 88: woke again, 235 EntrySet splits |

- The first step is small and stays flat for three passes. The explosion
  is stage 0's second round, and most of it is `NOTYPE`: variables left
  with no type in the new contours. An EntrySet split by type should not
  leave its own body untyped. That points at the split contours being
  reached with a formal nothing feeds, which is a defect of its own and
  the next thing to locate (`IFA_DBG_ESPERFUN` at pass 88-89 names the
  functions; this run's per-function list is only the top 12, where
  `__new__` gained 17).
- **Local repros of the same family (2026-12-21).** Adding
  `isinstance(node, ast.Constant)` (e2), or that and
  `isinstance(node.value, int)` (e3), to the walk in the repro below
  makes the analysis run past 900 s without finishing.

**A regression from this fix, found and fixed (2026-12-21).** e2 and e3
are 226's: on 479348ad, e2 compiles in 74 s and e3 stops in 70 s at the
module-level `node.value` read (the refusal above). On 5854641d e2 ran to
the 900 s limit at pass 34 with 1,116 violations.

- The two builds' stage traces are identical up to pass 9, where the
  route 4 slot split 25 EntrySets against 16. The extra 9 were the new
  by-CreationSet partition, splitting `append`, `__setitem__` and
  `__pyc_bind__` per Constant CreationSet ("2 named parts + rest of
  ~194"). The demand was the untagged `__deepcopy__` over the Constant
  clones. Its receiver is read out of a list element, and the formal walk
  went on through that element into the contours that filled the list.
- Splitting those contours cannot answer the demand: every part still
  stores into the same list CreationSet, so the element union and the
  demand return the next pass, and stage 0 then splits the new contours'
  confluences. That is splitting on structure.
- Fix: a contour is a candidate only if the walk reaches it without
  crossing a CreationSet's content. Past a member or element the values
  met in that CreationSet, which is the confluence (named by the first
  test of `backtrack_untagged` when it can be partitioned). The walk still
  continues through it to collect the feeders, so quameon's `self.charges`
  and 226's `node.value`, whose formal is in the reading contour, are
  unaffected. This applies to the one-class rule too, which had the same
  reach.
- With it: e2 compiles in 77 s and prints CPython's answer; e3 stops in
  72 s at the same refusal as on 479348ad. `make test`: 680 passed, 15
  known, 0 failed, 7 skew, both backends.
- Corpus `check__default__5854641d+482711c5`: every verdict as in
  `check__default__479348ad+7b6a756e`. othello3 and plcfrs were killed
  by the memory reaper during the parallel compile (rc=137); alone they
  compile (122 s at 5.3 GB, 18 s at 4.1 GB) and match CPython.
- Regression test: `tests/ast_deepcopy_walk_isinstance.py` (e2,
  permissive, 300 s timeout). Its `.check` holds the seven ifa/121
  warnings; `test_pyc.py` now compares a library module's path as
  `pyc_lib/<module>.py:N`, as it already did `__pyc__.py:N` (issues/111),
  since the path is the checkout's and the line moves with any edit.
- Diagnostic switch: `IFA_DBG_LOGFROM=N` holds the `-l` log tags off until
  pass N.
- Traced run `nfun` on `b` (before this fix, `-l s` from pass 88): stage
  0's 235 pass-88 splits are `append` 45, `__deepcopy__` 31 (+34 ledger),
  `__setitem__` 29, constructors and the iterator protocol. None of the
  split contours were made at passes 84-87; they are older container
  contours whose formals now see the CreationSets route 4 made at passes
  84-85. The `NOTYPE` detail was not captured (`IFA_DBG_VIOL` does not
  fire on these, `IFA_DBG_VIOLFUN` only in the final report). Run
  `ungated5` on `b` measures shedskin with this fix (next).

**shedskin with the formal-walk fix (2026-12-21, `b`, run `ungated5`,
commit 534c3685: `PYC_CSOWNER_DEFS1_UNGATED=1` plus `IFA_DBG_VIOLHIST`,
`IFA_DBG_UNTAGGED`).** Still refused (`program does not type`, pass 103,
1 h 44 min), but with far less left. Counting log lines of the form
`FILE.py:L:C: error` the same way in both runs:

| | `ungated4` | `ungated5` |
| --- | --- | --- |
| violations, last pass | 2,807 | 226 |
| error lines / distinct positions | 1,002 / 218 | 116 / 59 |

- The two runs' violation counts are identical through pass 85 (132).
- **The cascade still happens**: 132, 140, 262, 261, then 2,127 at pass 89
  (`NOTYPE` 59 -> 1,271, `SEND_ARGUMENT` 144 -> 767; `visit`,
  `smart_lookup_var`, `local_assignments`, `__ne__`). The formal walk was
  not its cause.
- **What changed is that it now drains**: 227 at pass 93, back to 2,049 at
  94, 226 at 98, and 226 at 102 and 103. The same functions return at 94,
  so the state is revisited rather than progressing.
- The residue is mostly one shape: `illegal call argument type ...
  Constant` (some `MatchSingleton`) at the AST class definitions in
  `pyc_lib/ast.py`. It is the `SEND_ARGUMENT` on CreationSet-level
  anonymous vars that first appears at passes 86-87 (13 -> 145) and never
  leaves (136 at the end). Others: `python.py:591-593` (`p` and the
  generator element untyped), the mixed `node.value` at `python.py:515-517`
  and `graph.py:1039`, and `getattr` with a computed name at
  `ast_utils.py:166`.

**A 7-line repro of a deepcopy refusal (2026-12-21; fixed the same day,
see "Routing a late copy" below).** This predates
226's changes: it failed the same way with both temporary switches on.
*Correction, same day:* the refusal is under `--strict` only. Without it
the program compiles with seven ifa/121 warnings and prints exactly what
CPython prints. So it is a precision gap in the same `__deepcopy__`
calls, not the error shedskin's run ends in: that run is permissive, and
its errors are `illegal call argument`.

```python
import ast
import copy
src = "x = 1\ny = x + 2.5\nz = [x, \"a\"]\n"
tree = ast.parse(src)
t2 = copy.deepcopy(tree)
for node in ast.walk(t2):
    print(type(node).__name__)
```

FA converges (pass 36, 0 violations); under `--strict`, codegen then refuses `ast.py:157`:
`cannot resolve the call to '__deepcopy__'` over every expr class's
`__deepcopy__`, with five `Constant.__deepcopy__` clones among them (ifa/121).

- Each Constant CreationSet holds a differently typed `value`, so each has
  its own `__deepcopy__` clone.
- A field such as `comprehension.iter` holds several of those CreationSets
  at once, and at run time they share one class tag. So
  `self.iter.__deepcopy__()` must choose between clones that nothing at
  run time tells apart.
- The confluence is the CreationSet whose member holds two Constants. It
  is the deepcopy's own copy (`P_prim_copy`, one creation point), so the
  untagged backtrack does not partition it: the same structure as 196's
  deepcopy item 1.
- Deepcopy alone, or the walk alone, compiles. The walk is what reads every
  copied field through one contour.

**Routing a late copy (2026-12-21).** The untagged backtrack splits
`__deepcopy__` per receiver CreationSet in one step, and each part's filter
names exactly one. A Constant copy made on a later pass fits no part, so its
edge is unrouted and is reported as `illegal call argument type`.
`repair_filtered_edge_coverage` was written for this case, but it was the
first thing stage 5 did, and it put all the newcomers into one contour. Two
changes in `fa.cc`:

- The repair is now step 1a of the stage driver: after stage 1, only when
  stage 1 did nothing, and before route 4. `PYC_DBG_STAGEDELTA` prints it as
  `EDGE_REPAIR`.
- When the contour's filter names one CreationSet and the newcomers are of
  the same class, each newcomer gets its own part. One contour for all of
  them makes fresh copies that carry their union.

Both parts are needed. On a program that deep-copies and dumps a tree:
repair at the start of every pass, lumped, 221 errors; after stage 1,
lumped, 48; after stage 1, one part each, 0.

Verified: the 7-line program above compiles under `--strict` on both
backends and matches CPython. `tests/ast_deepcopy_walk_isinstance.py` is now
`--strict` (its seven ifa/121 warnings are gone, and its `.check` with them),
and `tests/ast_deepcopy_late_copies.py` is new. C suite 683 passed, 0
failed; LLVM suite 690 passed, 1 compile timeout under load (the new test,
which passes alone with its limit raised to 600 s). Corpus
`check__default__efbd7b83+351dc657`: no program worse than in
`check__default__5854641d+482711c5`.

**It does nothing for shedskin (`b`, run `each2`, `ungated5`'s settings).**
Every stage and violation-histogram line is identical to `ungated5`'s: 226
violations, 116 error lines, still refused. `EDGE_REPAIR` never fired.

- *Corrected the same day by the probe run `uncov1`:* the repair never got a
  turn at passes 85-86. Stage 0 (`reroute_uncovered_edges`) acted there,
  which skips stage 1 and the repair with it (no `TYPE_CONFL` line is
  printed for those passes). Route 4 runs all the same, because
  `PYC_CSOWNER_DEFS1_UNGATED=1` ungates it, and it adds CreationSets.
- The sites are the repair's case. At pass 86, 134 sites, nearly all the
  element call in `list.__deepcopy__`: the match's filter admits the missing
  Constants (or MatchSingletons), and the parts' one-CreationSet filters
  leave them out. 12 sites at pass 85, 134 at 86, 133 at 87 and 88.
- From pass 87 to the cap, stage 1 acts on every pass, so the repair has no
  turn. It is starved by stage 1 as it was by stage 5's gate.
- Contrast run `repair0` (repair ahead of stage 1, lumped): first acted at
  pass 87, then on every other pass to 101, and ended with 1,001 error lines.

So the cause is the repros' and the schedule is not: on the repros stage 0
never acts. Two placements are being measured on shedskin with a temporary
switch: `when1` repairs also on a pass where stage 0 acted, `when2` on every
pass ahead of stage 1, both with one part per newcomer. On the repros both
give 0 errors and 0 warnings (`when2` takes more passes: 45 against 32, 31
against 28).

**Neither placement is enough: the copies never run out (2026-12-21).** Both
runs end refused at the pass cap.

| run | violations, last pass | error lines |
| --- | --- | --- |
| `each2` (committed placement) | 226 | 116 |
| `when1` (also when stage 0 acted) | 227 | 117 |
| `when2` (every pass, before stage 1) | 2,131 | 553 |

The repair now does its job and is undone. In `when2` the unrouted sites go
134, 8, 134, 7, 134, 7 over passes 86-91: the repair gives each newcomer a
part, each part's `__deepcopy__` makes a copy, route 4 gives those copies
CreationSets of their own (15 a round), and they come back as receivers that
fit no part. The missing Constants are new ones each round (#53080..,
#53219.., #53354.., #53467..). In `when1` the 2,000-violation jump at pass 88
still comes although only 8 sites were unrouted at 87.

**A one-second repro.** A copy that flows back into what is copied:

```python
import copy
class K:
    def __init__(self, v):
        self.v = v
class N:
    def __init__(self, kids):
        self.kids = kids
t = N([K(1), K(2.5), K("a")])
t = copy.deepcopy(t)
for k in t.kids:
    print(type(k).__name__)
```

`illegal call argument type ... K` at `class N`, permissive or strict. With
`u = copy.deepcopy(t)`, or `u = copy.deepcopy(copy.deepcopy(t))`, or no copy
at all, it compiles and matches CPython, so the feedback is the ingredient.
In a loop (`for i in range(3)`) it also fails. It predates dd0a146a: efbd7b83
refuses both, with different messages. The `ast` form (`tree =
copy.deepcopy(tree)` twice, then a walk) gives shedskin's errors at the same
`pyc_lib/ast.py` lines.

(Printing `k.v` instead is not a repro: the list's union of int, float and
str is refused with no copy in the program.)

**Fix (2026-12-21, `copy_source_cs` in `fa.cc`).** A copy of a `K` holding an
int is a `K` holding an int. When route 4's partition (`split_css_by_defs`)
would give a group of creation points a new CreationSet, and each of them is
a `P_prim_copy` whose operand holds one CreationSet of that sym, the group
goes to that source CreationSet instead. Conditions, each found by a failure:

- *Everything the copying contour stores in a field is already in that field
  of the source*, compared without constants, and untagged values by sym.
  Without this every `BinOp` whose children were copied went back to its
  source, merging two trees the program keeps apart: `late_copies` and
  `walk_isinstance` went from about 85 s to past their 600 s and 300 s
  limits. Leaves go back first, parents once their children match.
- *If only untagged values disagree and a higher stage acted, wait.* A new
  `__deepcopy__` contour still reads the contour all scalars' copies share.
  Deciding then made a new CreationSet, hence a new contour, whose scalars
  were unsettled in turn.
- *A CreationSet that took a copy back is not partitioned on that pass.* Its
  types do not describe the newcomer yet, and it was put straight out again.

This is not the deleted `PYC_CSDEFREUSE` (join any CreationSet with equal
content; it broke sudoku5 and sunfish): only a copy, only to its own source.
Nor the sharing that `fa_prims.cc` warns of at `P_prim_copy`: that one was
done while types were flowing, this one at the split stage.

A source CreationSet that must later be split from its copies is the one
being partitioned then, and the copy is not handed back to it. No test shows
this: three programs written for it (a copy whose field is then assigned
another type, or appended to) are refused with and without the fix.

| | before | after |
| --- | --- | --- |
| the program above | refused | 11 passes |
| the same in a loop | refused | 16 passes |
| `ast`, `tree = copy.deepcopy(tree)` once / twice, then a walk | refused | 43 / 42 passes |

All `--strict` and as CPython. Tests: `tests/deepcopy_fed_back.py`,
`tests/deepcopy_fed_back_loop.py`. C suite 684 passed, LLVM suite 692
passed, 0 failed in both; corpus `check__default__e7fa3662+1d532daa` is
identical in every column to `check__default__efbd7b83+351dc657`.

**On shedskin it changes no error (`b`, run `copysrc2`, `each2`'s settings).**
226 violations at the last pass and the same 116 error lines as `each2`,
still refused. The stages are identical through pass 84. After that:

- Route 4 hands back 2 groups of copies at pass 85 (one Constant, one
  MatchSingleton) and 9 at pass 88 (5 and 4), and still makes 4 new
  CreationSets for such copies at pass 85.
- The five Constants handed back at pass 88 are taken out again at pass 89:
  each source CreationSet is itself partitioned, its two creation points on
  different assign sets (`cs=31344 KEY defs=2 groups=2`), and the copy gets a
  new CreationSet after all. `took_copy` protects one pass only. Not
  explained yet: which assign sets differ.
- Route 4 makes no Constant or MatchSingleton CreationSet after pass 89.
- `EDGE_REPAIR` never fires. Stage 1 acts on every pass from 87, with fewer
  new EntrySets each time (191 at pass 87, 27 at 95, 1 at 100, 0 at 101), and
  the pass cap ends the run at 103. The repair runs only when stage 1 is
  idle, so it never had a turn.

**With the pass cap raised, shedskin's Constant errors are gone (2026-12-22,
`cap200`: `copysrc2` with `IFA_PASS_LIMIT=200`).** Still refused, 2 h 13 min.

| | `copysrc2`, cap 100 | `cap200` |
| --- | --- | --- |
| violations, last pass | 226 | 101 |
| error lines | 116 | 23 |
| of them on Constant / MatchSingleton | 88 / 5 | 0 / 0 |

- `EDGE_REPAIR` acts at passes 103, 108, 111 and 114, with 19, 12, 7 and 13
  new EntrySets. Violations are 226 before each and 101 from pass 117 on.
- Copies are still partitioned out until pass 116, so the copying did not
  stop at pass 89 as `copysrc2` suggested. It stops after 116.
- From pass 146 route 4 reports work on every pass and makes no contour,
  until the loop stops at 159. That is churn, not convergence.

**`copy_source_cs` is needed for it (control run `cap200old`, `each2`'s
compiler, without it, at the same cap).**

| cap 200 | without (`cap200old`) | with (`cap200`) |
| --- | --- | --- |
| `EDGE_REPAIR` passes | 103, 108, 111, 123, 136 | 103, 108, 111, 114 |
| new EntrySets each | 23, 23, 23, 23, 23 | 19, 12, 7, 13 |
| violations, last pass | 3,439 (pass 141) | 101 (pass 159) |
| error lines | 517 | 23 |

Without it every repair makes the same 23 EntrySets, route 4 gives the new
copies 15 to 17 CreationSets on the next pass, and the violations are back
at 226 when the repair next runs. Neither run reached the cap. The higher
cap alone makes shedskin worse (116 to 517 error lines), and the fix alone
changes nothing there: it takes both.

The 23 error lines left are not this issue's shape:

- 17 at shedskin's `python.py:591-593`: `element`, `p` and the generator's
  `nextval` have no type, and int64 and closure are illegal arguments there;
- `ast_utils.py:166` (2): a `getattr` name not known at compile time
  (issues/219);
- `python.py:515`, `:517` and `graph.py:1039`: a node mixed with the scalars;
- `infer.py:2272`: no type.

The default cap is 200 since 2026-12-22 (it was 100). Raising it
changes nothing in the corpus: `check__IFA_PASS_LIMIT_200__e7fa3662+069bea86`
is identical to the default arm in every column on 77 programs, and took as
long (364 s against 360 s). What it costs is a slower refusal for a program
that never converges.

## The 17 errors at `python.py:591-593`: a generator that never yields (2026-12-22)

```python
if any(name in vars for vars in mv.current_with_vars if vars):
```

Only `cpp.py` appends to `current_with_vars`, and `phase1.py` never runs it,
so the list is always empty and the generator never yields. Five lines
reproduce it in a second: a `yield` in a loop over a list nothing is added
to, and a `for` over the generator.

**Mechanism.** For a list, the consumer's loop is dead, because
`__list_iter__.__pyc_more__` folds on `len` being the constant 0 (ifa/175). A
generator's `__pyc_more__` was `has_next`, a run-time bool, so its loop stayed
live and read a value with no type. The coroutine handle had no type either:
the body's return type doubled as the sample of what it yields.

**Fix.** Each yield stores its value and `yielded = True` in the generator's
own object (`gen_yield_store`), as `return X` stores `retval`. With no live
yield, `yielded` stays the constant False and `__pyc_more__` folds. The body
now returns the handle and nothing else, so the never-taken branch per yield
and the type sample are gone. Test: `tests/generator_never_yields.py`.

`:591` and `:592` read `mv.exc_names`, a dict, and `infer.py:2272` writes it.
A never-written dict alone compiles, so whether those errors were a cascade
of the generator's is not known until shedskin is run again.

**Two older defects this exposed.** `tests/constant_value_isinstance.py`,
which has no generator, began to fail. The committed compiler refused it too
under 7 of 12 harmless paddings of the library (unused classes added, which
only shift ids):

- *A list asked as a set.* The untagged backtrack's `seed` filled `amb` with
  `add`, and `n_amb` asked it `set_in`. Past a few members that is a hash
  probe, so which `Constant`s counted as feeders followed `id % n`. It is a
  set now, and all 12 paddings take the same path.
- *`isinstance(n, C) and <False>` was `bool`.* That path was refused every
  time: the value that ends an `and` at an undecided bool operand can only be
  False, but the operand itself was moved. Outside a boolean context, an
  operand known to be a bool now moves the constant (True for `or`). Test:
  `tests/and_or_known_bool_value.py`.

With both, the 12 paddings pass in 7 passes each, against 11 to 13 for the
ones that passed before.

**Measured.** Every `make test` gate passes. The warning text of
`and_or_mixed_numeric_value` changed: it had named the line before the one
that makes the bool. Corpus `check__default__e7fa3662+5024f187` against
`+1d532daa`: every verdict, warning count and output identical on 77
programs, +37 EntrySets, +228 CreationSets. A first sweep at the default
`-j 16` lost sunfish, plcfrs and othello3 to rc 137 on the 29 GB box; alone
each compiles as before, so it was redone at `-j 8`.

## On shedskin: the generator's errors go, then a crash (2026-12-22, `gen200`)

Same environment and cap as `cap200`, with the generator fix. The run
aborted at pass 149 on `partial_application`'s `cs->defs.n == 1`, so it has no
error lines to compare. Its violations do compare, at pass 147:

| | `cap200` | `gen200` |
| --- | --- | --- |
| violations | 101 | 77 |
| `nextval`, `<genexpr>`, `any`, `__next__`, `__pyc_advance__` | 22 | 0 |
| `visit` | 51 | 51 |
| `__contains__` | 20 | 20 |

So the generator's own violations are gone. `cap200`'s endless route 4 tail is
too: route 4 is idle at pass 146, and the VIOLATION stage, which never ran in
`cap200`, gets its first turn. It makes 58 EntrySets, violations go
77, 154, 220, and the crash follows.

**The crash.** Five lines reproduce the assertion:

```python
f = copy.deepcopy(g)     # g is a plain function
h = copy.copy(g)
print(f(1), h(2))
```

`P_prim_copy` made its result a creation point of the function's own sym.
`application` takes a function CreationSet with defs for a closure, and two
copies gave it two defs. One copy did not crash, but called something with no
captured function: `expression has no type`. In CPython a function's copy is
the function, and codegen already compiled it so; the analysis now flows the
source's CreationSet. Test: `tests/copy_function.py`. Bound methods and
classes were a separate gap: [227](closed/227-copying-a-bound-method-or-a-class.md), fixed the same day.

That this was the copy shedskin crashed on is inferred, not observed: the
log does not name the CreationSet. `gen200b` repeats the run with the fix and
prints it if the assertion fails again.

Every `make test` gate passes. Corpus `check__default__d6a1895b+e5f76047`
against `+5024f187`: identical in every column on 77 programs.

**`gen200b`: past the crash, then stuck in call matching (2026-12-22).** The
assertion no longer fires. Pass 149 ended at 220 violations as before, and
the next pass ran for 3 h 25 min without finishing, so the run was aborted
with a core. It has no error lines. The core shows one attribute read
in the property getter `__pyc_get_name__`, inside nested
`partial_application`:

- the attribute's value has 701 types and the receiver 11;
- four closures deep, the called value has 728 types at every level, and
  each level adds one captured argument with 727 types: 11, 727, 727, 727,
  727;
- `Matcher::find_best_matches` enumerates over those arguments.

So a field that should hold a name holds nearly every type in the program,
including closures that capture the same union. The slow matching is the
symptom. What put the union there is not known; it appears after the
VIOLATION stage's split at pass 146.

**`gen200c`: the same stall with ifa/225 fixed.** The same run on `d22051b3`
(with [ifa/225](../ifa/issues/closed/225-FA-a-split-edge-goes-back-by-a-recorded-route.md)
fixed) stalled after pass 138, for at least 30 minutes, so that defect is
not the cause. Both stalls come three passes after the VIOLATION stage's
first split:

| | `gen200b` | `gen200c` |
| --- | --- | --- |
| VIOLATION stage first acts | pass 146, 58 EntrySets | pass 135, 34 EntrySets |
| violations, then | 77, 154, 220 | 76, 117, 168 |
| last pass finished | 149 | 138 |

In `gen200c` every added violation is in `visit` (`ast_utils.py:160`):
`PRIMITIVE_ARGUMENT` on `method` goes 16, 39, 56 and `NOTYPE` 32, 50, 84. All
others are unchanged. `method` is `"visit_" + node.__class__.__name__`, the
selector of a `getattr`, so before the split 16 contours already have a
selector that is not a constant, and the split multiplies them instead of
fixing them. In the stalled pass the EntrySet and CreationSet counts are
those of pass 138 (`visit`: 145 contours) and the violations have reached
1,021: contours are not being added, types are spreading.

Hypothesis, not shown: a `getattr` with an unknown selector yields every
attribute, and that is the union seen in `gen200b`'s core. The question to
answer is why those 16 `visit` contours have no constant `method`.
`cap135` runs the same tree with `IFA_PASS_LIMIT=135` to get the error list
from before the split.

**`cap135`: 19 error lines at five places, and what three share
(2026-12-22).** The cap overshot by the split it was meant to avoid (it
ended at pass 138, 168 violations), so the ten `ast_utils.py:166` lines are
inflated. The others: `python.py:591` (7, `mv.exc_names`, an empty dict's
key) and three unions of scalars and AST nodes at `python.py:515`,
`python.py:517` and `graph.py:1039`. Those three read `.value` after an
`isinstance(x, ast.Attribute)` test. Only a `Constant`'s value is a scalar,
so the test was not narrowing. Two defects, each reproduced in ten lines:

1. **An `and` / `or` test was merged into one bool, then branched on.** What
   each operand established is lost at the merge. `while isinstance(x, A)
   and p: x = x.value` then reads `C.value`. Outside a loop, contour
   splitting usually hid it. Conditions (`if`, `elif`, `while`, `assert`,
   comprehension filters, ternaries) now branch at each operand, as CPython
   compiles them (`build_test_pyda`).
2. **A failed `assert` could fall through.** The check after
   `__pyc_assert_fail__` had a "nothing pending" edge to the next statement,
   and the un-narrowed operand came back over it. That edge now leaves too.

Sharing a branch target exposed a C backend bug: an `if` that folds to a
block already written emitted no jump (`write_c_pnode`). `match` guards
still go through a merged bool.

Tests: `tests/narrow_and_condition.py`, `tests/narrow_after_assert.py`,
`tests/short_circuit_conditions.py`, `tests/assert_or_shared_target.py`.
It does not give `visit` its constant `method` (`cond2`, below).

It also exposed one in dead-code removal, which gave wrong output: a branch
was kept only if live code was dominated by it, and in `if a or b: S` b's
test does not dominate S, so b was dropped and S ran or not by whatever the
C writer fell into (`tests/short_circuit_narrows_module_global.py` printed
4 for 0). A branch is now also live when live code is control dependent on
it (`mark_live_pnodes`, the reverse dominance frontier).

**Verification.** Every `make test` gate passes (699 tests on each backend).
Corpus `check__default__d22051b3+54c2bdf0` against `b277615b+84b94fe7`: no
verdict or warning count changed on 77 programs; EntrySets 37372 -> 37352,
CreationSets 160880 -> 160759 (`dijkstra` -18 / -64).

**`cond2`: the stall is unchanged (2026-12-23).** The same shedskin run with
these fixes, cap 200. Before the split it holds 70 violations (`gen200c`: 76),
and `visit` still has 16 contours whose `method` is not constant, stable over
passes 107 to 110. The VIOLATION stage first acts at pass 109 (56 EntrySets,
earlier than `gen200c`'s 135); `method` goes 16 -> 59 and the total 70 -> 171,
then 159. The next pass took about 6.5 hours, in call matching (`Matcher::update_match_map`
under `add_prim_send_constraints`, by a backtrace), and ended with 53,041
violations and 53,203 CreationSets (from about 38,400). So this is an
explosion, not a hang, and `gen200b` and `gen200c`, stopped earlier, may have
been in such a pass rather than stuck. So the narrowing defects were real but are not
the cause of the stall; the 16 `visit` contours remain the thing to explain.

`viol1` (started 2026-12-23) repeats `cond2` with a print-only probe, kept in
`b`'s copy only, that lists the types and callers of the `visit` contours
whose `method` is not constant, and exits after pass 111. A constant `method`
needs `node` to hold exactly one class (`P_prim_class_name`, `P_prim_strcat`),
so the question is which contours merge several, and who calls them.

**Result** (2026-12-23, two hours; every PASSEND line equals `cond2`'s).
Before the split, passes 107 to 110, the 16 contours are 2 `ModuleVisitor`
CreationSets times 8 groups of `node` types: the statement lists (57 and 28
types), the expressions (68), and two small groups with None (4 and 2). All
are called from `graph.py:210`, whose own `visit` contours hold the same
unions. So the merge is the AST itself: one call passes a child of any type.

After it, at pass 111, 55 of the 59 contours hold ONE class, in two or more
CreationSets (`YieldFrom#30880 YieldFrom#50968`), and `method` is still plain
`str` in each. The split did what the demand asked and the demand did not go
away; `cond2` still counts 55 at pass 112. This is the open question:
`"visit_" + node.__class__.__name__` should be a constant for one class.

Not the cause, by reading and by test: `P_prim_class_name` and
`P_prim_typeof` work per class, not per CreationSet. A 40-line visitor over
`ast.parse` with this `visit` compiles and matches CPython. The probe prints
only named variables, so it does not show which step loses the constant.

Next: print the types of the unnamed temporaries (the results of `typeof`,
`class_name` and `strcat`) for the single-class contours at pass 111.

`viol2` (2026-12-23) was meant to be that run and was launched without
`PYC_CSOWNER_DEFS1_UNGATED=1` and `IFA_PASS_LIMIT=200`, so it took another path
from pass 1: 9,332 violations at pass 52 against `viol1`'s 89, passes of 7 to
28 minutes, stopped after 62. It says nothing about `visit`. Five short
repeats, three with random addresses, were identical to it, so the analysis
does not depend on memory layout; with the two flags a repeat matches `viol1`.
`viol3` is the corrected run.

**Result of `viol3`** (2026-12-23, 1 h 54 min; every PASSEND line equals
`viol1`'s). At pass 111, in all 55 single-class contours of `visit`:

| step | value |
| --- | --- |
| `node` | one class, in 1 or 2 CreationSets |
| `typeof` | that class |
| `class_name` | its constant, `'Break'` |
| `"visit_" + ...` | plain `str` |

So the constant is lost in the addition, and nowhere before it. `+` is a call
of `str.__add__` (`__pyc__/01_str.py`), a function every string addition
shares, and `P_prim_strcat` inside it gives a constant only when each operand
is ONE constant. The likely cause, not yet confirmed: the `__add__` contour
these calls reach still merges the class names, so the split that separated
`visit` did not reach its callee. The probe printed `visit`'s contours, not
`__add__`'s.

The pattern alone is fine: a generated visitor over 8, 30 and 60 classes
compiles and matches CPython. What differs in shedskin is open. Next: print
the `str.__add__` contours that `visit` calls, with their other callers, and
whether the demand on `getattr`'s name reaches them.

**Result of `add1`** (2026-12-24, passes 110 to 112; every PASSEND line equals
`viol3`'s). The likely cause above is wrong: the split does reach `__add__`, one
pass after it separates `visit`, and `viol3` stopped at pass 111.

| pass | additions in `visit` with a constant class name | `__add__` contours they reach |
| --- | --- | --- |
| 110 | 4 of 16 | 2, shared |
| 111 | 55 of 59 | 1, shared by all |
| 112 | 55 of 55 | 55, one each: `'visit_'` and one name |

The 55 contours were made at the end of pass 112, where the run's own stop
(`STOPPASS`) ended it, so their results were still empty. Whether `"visit_" + name`
is then a constant, and what the violation count (171, then 159) does, needs a run
that goes past pass 113.

**Result of `add2`** (2026-12-24; same path, past `add1`'s stop). The constant
arrives. The pass after the split ran from 02:38 to 09:18, the same pass that took
6.5 hours in `cond2`, and ended with the same 53,041 violations and 53,203
CreationSets. Of the `visit` contours:

| after | `method` not constant |
| --- | --- |
| pass 111 | 59 |
| pass 112 | 55 |
| the re-analysis of 112 | 13 |

In the 13, one of the four `__add__` contours they reach still has several
callers, some with a constant name and some with `str`. For the rest `getattr`
now finds shedskin's own methods (`visit_ClassDef`, `visit_ListComp` and others
are called, each from its own class), so the violations are what the analysis says
of code it reaches for the first time, not a failure of the split.

**Where the 6.5 hours go.** Of 11 stack samples, 9 are in the garbage collector,
on one thread. Three samples in a row, 5 s apart, are the same collection, so one
collection of the 22 GB heap takes over 10 s. What sets one off is whichever
allocation comes next: 5 of the 9 are `Matcher::prefilter_candidates`
(`ifa/if1/pattern.cc`), 3 `match_cache_hit` (that one collection) and 1
`update_match_map`. With no candidate list, every function being visible, the
prefilter copied the whole set a later position admits, thousands of functions,
for each dispatch. It now walks the position that admits the fewest and probes the
others, and builds no such set. `add3` is the same run with that.
Locally the generated C is the same for go, sunfish, msp_ss and othello3; analysis
is 12% faster on sunfish, 7% on msp_ss, unchanged on the other two.

**Parallel marking removes it (`add4`).** The Boehm GC in `/usr/local/lib` on that
machine marks on one thread. The distribution's `libgc.so.1`, preloaded, with
`GC_start_mark_threads()` called at startup and `GC_MARKERS=12`:

| | reach pass 112 | the re-analysis of 112 | resident |
| --- | --- | --- | --- |
| `add2`, one thread | 1 h 49 min | 6 h 30 min | 25 GB |
| `add4`, 12 threads, and the prefilter change | 55 min | 41 min | 36 GB |

Both end with 53,041 violations. `add3`, the prefilter change on one thread, was
stopped at the start of that pass to free memory, so how the gain divides between
the two changes was not measured there; it reached pass 112 no faster than `add2`
(other jobs were running), and `add4` ran the same binary as `add3`.

`add4` was killed at the run script's 40 GB limit 19 minutes into the pass after
that, so whether the violations come down is still open. `add5` repeats it with a
55 GB limit and `GC_FREE_SPACE_DIVISOR=6`, which collects more often to keep the
heap smaller.

**`add2` ended in pass 115**, killed at its script's 40 GB limit: 53,001 violations after pass 113,
52,212 after 114, most of them in `re`'s `_match_from`. Those were a victim of a union of about 1,000
classes reaching it, not a fault in `re`.

## It stops at 55 violations (2026-12-27, `main1` and `main2`)

`main1` is `9cfa0e3d` with the first half of [275](closed/275-a-class-fan-out-edge-returns-to-another-classs-contour.md)
(`0be1c2be`); `main2` adds the second half (`5b6cc010`), needed because the first alone could dispatch
to the wrong clone. Limit 75 GB, `IFA_PASS_LIMIT=200`.

| | `main1` | `main2` |
| --- | --- | --- |
| stopped by the stall guard; last pass | 128 | 128 |
| wall time | 72 min | 62 min |
| violations | 55 | 55 |
| error lines | 8, in 3 places | 8, in 3 places |

The violation counts agree at every pass compared. The error lines:

- `ast_utils.py:166` (2): `getattr(self, method, None)`, the name is not constant. `method` is
  the violation in 12 contours of `BaseNodeVisitor.visit`.
- `python.py:591` (5) and `infer.py:2272` (1): `mv.exc_names`, a dict with no element type.

**The second is probably the first's consequence** (from `main2`'s contours). `exc_names` is filled
only by `default_var(..., exc_name=True)`, called from the handlers of a `try`, so from a visitor
method. Of the 29 `BaseNodeVisitor.visit` contours, 15 still hold several node classes (73, 57, 28,
and `None` with 1 or 3), one of the 28 being every statement class. `visit` is never partitioned by
class there. While its name is unknown no visitor method is called, the store has no call edge, and
the dict stays empty.

**Why `visit` is never partitioned: the VIOLATION stage never ran.** It answers the demand for a constant
name, behind the cascade gate, so only on a pass where stages 1-4 found nothing. In 128 passes
that never happened before the stall guard fired: the count was 55 from pass 101, and at pass 124
the guard stopped the analysis. `STAGEDELTA` shows TYPE_CONFL acting in 114 passes, CS_DEF_PARTITION
in 67, VIOLATION in none, and `IFA_DBG_NAMEBT` printed nothing. So "the gate cannot lose a demand,
since the loop ends only on a pass where no stage acted" does not hold when the guard ends the loop.

Tried, not committed: before the guard stops, a VIOLATION stage that has not run since the counters
last restarted gets one pass of its own; if it splits, the counters restart.

17 small visitors with `None` nodes, 4 to 40 classes, a second visitor class and other `"visit_" + x`
callers do not reproduce it: they compile and match CPython.

### `turn1`: with that pass, 158 violations become 41,590

`turn1` is `main2` with the uncommitted change. At pass 125 the VIOLATION stage got its pass and
partitioned `visit` by class; the visitor methods are then reached for the first time.

| flow ends | violations | resident | time of day |
| --- | --- | --- | --- |
| pass 127 | 173 | | |
| pass 128 | 158 | 19 GB | 13:35 |
| pass 128, re-analysis | 41,590 | 32 GB | 14:07 |
| pass 129 | 41,557 | 52 GB | 15:16 |
| pass 130 | 41,824 | 64 GB | 18:55 |

Stopped by hand in pass 131 at 66 GB; the count was not falling. In the one re-analysis after pass
128 the containers with an irrepresentable element (`CSIRREP`) go from 0 to 456, the widest holding 814
CreationSets, and most of the violation lines have a value about 810 wide. That union mixes AST
nodes with `RootLogger` and `StreamHandler`, so it is one merge feeding everything, not many
separate ones. 
**One path runs through a shared list, `list#35633`, but it is not the cause** (see `late1` and
`late2` below) (`birthA`, `birthB`, `arr1`: print-only probes that
record when a class first reaches a variable and walk back). `Function.parent`, which holds a module,
class or function, receives the AST operator `Add` in that flow, along:

- `do_for`'s `node` -> the tuple `(node, 1)` -> `visit_Assign`'s `rvalue` -> `slice`'s `replace`
- -> `nodes2 + [replace]` (`list#36407`, 61 creation points) -> `list#35633`
- -> `self.classes[...]` in `visit_ClassDef` -> `Function.parent`

`visit_FunctionDef`'s `parent` receives it from the same list, by `cl.ancestors_upto(None)`. A set
reaching `visit`'s `node` passes through it as well.

`list#35633` is the first `[]` container made. It had 127 creation points and a representable element
at pass 127, and 251 creation points during the re-analysis. A creation point reached for the first
time joins the first compatible creator of its class (`creation_point`, the start-merged route),
which at pass 1 is an undecided root, but at pass 128 is a settled CreationSet the rest of the
program reads. So everything the visitor methods put in a list reaches all of its readers in one
flow, before any demand can be asked.

**Refuted.** Two arms, active from pass 126 (experiment on `b`, never in the main tree). `late1`: a
creation point first reached after its class's CreationSets were partitioned shares a fresh root
with the others reached in that flow. `late2`, an upper bound: each such point gets its own.

| | re-analysis of 128 | after pass 129 | irrepresentable containers (128) |
| --- | --- | --- | --- |
| `turn1` | 41,590 | 41,557 | 456 |
| `late1` | 39,892 | 39,855 | 448 |
| `late2` | 56,153 | 56,116 | 456 |

The stop condition written before the run was: if `late2` still leaves tens of thousands, the shared
container is not the cause. It does. The path above is real, but the classes also meet elsewhere,
so changing which CreationSet a late creation point joins is not the fix.

**An earlier turn does not fix it either** (`plat1`, experiment on `b`). `visit`'s name is unresolved
from pass 9, when 3 violations are left, so lateness was the next suspect: three passes that leave
the violation count unchanged gave the VIOLATION stage its own pass.

| pass | violations | |
| --- | --- | --- |
| 15 | 3 | VIOLATION's own pass: nothing to split |
| 45 | 66 | VIOLATION's own pass: 67 new contours, `visit` partitioned |
| 49, re-analysis | 40,528 | 359 irrepresentable containers, the widest 764 |
| 51 | 13 | total CreationSets fall from 58,164 to 37,253 |
| 58 | 37,729 | after CONST_DEMAND acted at pass 55 |
| 59 | 37,476 | 55 GB; stopped by hand |

The jump has the same size at pass 49 as at 128, so lateness is not the cause. The fall to 13 is not
progress: one `visit` name is unresolved again (`ast_utils.py:166`), `__setitem__` goes from 627
contours to 129, and the visitor code is no longer reached. Why a resolved name is lost there is
not known.

**Nor are the shared empty containers** (2026-12-28, resumed from an in-memory checkpoint before
pass 49's flow, ifa/198). At pass 49, 42 merged containers have creation points nothing has written
yet, 264 in all. Arm A gave those their own CreationSets: 52,532 violations. Arm B did it for every
list, dict and set, new ones included: 52,471. The unchanged arm has 40,528. With containers apart,
the classes still meet in shared contours of small library methods (`append`, `__getitem__`,
`__setitem__`), which write one union into several receivers.

**Open: stage 0 keeps the type splitter from running.** In the five blown-up passes checked (49, 58,
59, 128, 129) TYPE_CONFL never ran, because `reroute_uncovered_edges` returned nonzero and gates it.
In the jumps that recovered (passes 24 to 35) it ran every pass and split 284 to 1,085 contours. At
pass 128 the re-routing minted 64 `visit` contours for classes that only the pollution brought there
(`set`, `RootLogger`), so the pollution keeps stage 0 busy.

- `hold1` (from the same checkpoint, the class partition hidden from the split stages while
  containers are over 100 wide): TYPE_CONFL ran and added 3,368 contours, CS_DEF_PARTITION 84 more
  and 266 CreationSets. **The effect was not measured.** The next flow ran from 14:06 and the
  process ended before 15:55 without finishing it, with no message; its exit status was not kept.
  The last count in its log, 40,495, is from before the split.
- `s0a` (a fresh run, `PYC_VIOLPLATEAU=3`, TYPE_CONFL no longer gated by stage 0). **The change does
  not prevent the jump**: 187 violations become 40,464 at pass 47. `plat1`'s path has it at pass 49.
  Afterwards TYPE_CONFL split 3,348 contours, and the count went 40,432, 311, 10 (passes 47 to 49) and
  stayed at 10 through pass 55. **That is not a recovery**; it is `plat1`'s false 13 again.
  `ast_utils.py:166` (`getattr(self, "visit_" + ...)` in `visit`) is unresolved again, `append` falls
  from 458 contours before the jump to 107, total CreationSets from 58,160 to 37,009, and the visitor
  code is no longer reached. VIOLATION's own pass at 52 found nothing to split, so the partition of
  `visit` is lost and not remade. Ungating TYPE_CONFL is therefore not the fix for shedskin.

**What sets the jump off.** In both runs it is the flow right after a TYPE_CONFL step of 112 or 113
contours that follows the partition of `visit`. Listing the 118 newest contours before pass 49's flow:
56 are `visit` (`ast_utils.py:162`), nearly all for one AST class each (`Break`, `Assign`, `Yield`,
...). So the step finishes the per-class partition of `visit`, which is the wanted split. The likely
reading was that the visitor methods it resolves are then analysed for the first time. **Checked, and
true** (probe `reach`, same checkpoint): 71 s into the flow it had reached 233 functions for the first
time, 73 of them in `graph.py`. 82% of the first 20,000 values over 100 classes wide are in contours
that already existed. About 110 classes is legitimate, though: a `_children` list really holds every
node class. The pollution shows sooner in unions the program never makes, a number beside a node class.

### Where a number first meets a node class: two entries (2026-12-28)

Probes `imix` and `imix2` report the first such meetings, with the values that feed them. None exists
in an EntrySet or container before the flow.

1. **A shared list.** `visit_AnnAssign` (`graph.py:1982`), reached for
   the first time, makes a list that joins `list#36407`, whose other creation points are `[0] * n` in
   `re.py:972` and `random.py:30`. The node classes then run through `_match_from`.
2. **A field read that `isinstance` does not narrow.** With every container kept apart (`SEPMODE=B`),
   the first meeting is `visit_AugAssign`, `graph.py:1489`:

   ```python
   elif isinstance(clone.target, ast.Attribute):
       lnode = ast.Attribute(clone.target.value, ...)
   ```

   The second read of `clone.target` still has every expression class, so `.value` includes
   `Constant.value`: `{None, bool, int, float, str, Ellipsis}`. That goes into the new `Attribute`'s
   `value`, and `deepcopy` carries it to the other classes. `visit_For` (`graph.py:1704`) does the same
   after an `assert isinstance(node.target, ast.Attribute)`.

This explains why separating the containers alone left 52,471 violations: it closes the first entry
only. No split can close the second, because one contour with one receiver already has the wrong type.
It is general defect 1 above, still open. That note called a single such site a wrong lead for the
memory blow-up of that time; this is a different site, and its effect on the count is not measured yet.
`graph.py`, `infer.py`, `cpp.py`, `ast_utils.py` and `python.py` have about 208 `isinstance` lines on a field.

Repro, valid Python that prints `x`, `y.z`, `-`; pyc refuses it (`holds both a number and an object`),
and compiles it once `node.target` is read into a local first:

```python
class Expr: pass
class Name(Expr):
    def __init__(self, id): self.id = id
class Attr(Expr):
    def __init__(self, value, attr): self.value = value; self.attr = attr
class Num(Expr):
    def __init__(self, value): self.value = value
class Aug:
    def __init__(self, target): self.target = target
def show(e): return e.id if isinstance(e, Name) else "?"
def direct(node):
    if isinstance(node.target, Name):
        return node.target.id
    elif isinstance(node.target, Attr):
        return show(node.target.value) + "." + node.target.attr
    return "-"
for a in [Aug(Name("x")), Aug(Attr(Name("y"), "z")), Aug(Num(3))]:
    print(direct(a))
```

A fix has to keep CPython's answer when something between the test and the second read can change the
field: a store to a field of that name, a call that may do one, or a property.

**Fixed: the next read of the field is narrowed** (2026-12-28; `python_ifa_fieldload.cc`, `PYC_FIELDREUSE=0`
turns it off). The frontend reuses the guard's load of `x.f`, as ifa/177 does for a module variable, in
an `if`'s branch, a ternary's true arm, the later operands of `and` / `or`, and the statements after an
`assert` or after an `if` whose body leaves. A reuse ends at a store to a field of that name, a new
binding of `x`, a `yield` or `await`, a mention of `__init__`, and any call, except that a call does not
end it when every store of the field in the program is `self.f = ...` in an `__init__`. Properties are
never reused. In the port `op`, `ctx`, `target`, `iter`, `slice`, `thing`, `right`, `type`, `elt` and
`optional_vars` are such fields; `value`, `func` and `parent` are stored elsewhere, so a call ends theirs.

Tests: `field_isinstance_narrows` (the repro and the other shapes) and `field_load_reuse_kills` (every way
to change the field in between), both `--strict`, both backends. Checks: 968 passed
and 0 failed on each backend, test-ir clean, the 300 random visitors the same program by program (270 ok,
30 refused, 0 wrong), and the corpus sweep's verdicts the same for all 77. Contours moved in three
programs: plcfrs 1382 to 1388, sunfish 1004 to 1005, and CreationSets only in pylife. Shedskin run `f1`
on `b` started 21:00.

**`f1`: no jump at pass 49; one at 75** (same settings as `plat1`, no other change). Violations: 16,458 at pass 30, 399
at 35, 19,468 at 36, 774 at 40, 384 at 45, 433 at 50, 378 at 56. The widest container holds 425 classes at
pass 36 and 4 or 5 from pass 44 on, against 764 at `plat1`'s pass 49. The code analysed grows, unlike in
the false recoveries: `append` has 565 contours at pass 51 against 458 before the old jump, total
CreationSets 53,935 at pass 55, and some of the errors left are inside `graph.py`. TYPE_CONFL ran on
every pass from 44 on, with stage 0's gate as it was. About 40 of the 378 violations at pass 56 are
`ast_utils.py:166`, where some contours of `visit` still cannot name the method.

**It settled at 134 violations, and then stage 5 undid it.** 113 at pass 58, 137 at 65, 134 from 71 to 74:
TYPE_CONFL made 5, 4 and 1 contours at passes 70, 71 and 72 and nothing else had work. VIOLATION then ran
in its own pass (73) and made 47 contours. `visit`'s violations went from 42 to 112 and the total from 134
to 316; CS_DEF_PARTITION answered with 107 CreationSets, and pass 75 ended at 69,199, with containers of up
to 1145 classes. Memory went to 63 GB. Stopped by hand there (log kept on `b` as `ck/f1/main_to_p75.log`).

The 134 at pass 74 are the first settled list for shedskin with its visitor code reached:

| violations | where |
|---|---|
| 60 | boxing (k6): 40 in `__pyc_deepcopy__`, 19 on a CreationSet, 1 other. By line, 54 are `ast.py:913` (`Constant.__init__`), 3 `MatchSingleton` |
| 42 | `ast_utils.py:166`, `visit`'s method lookup: 26 k5, 16 k0 |
| 20 | `dict.__contains__` (`__pyc__.py:5185`, 5186) |
| 12 | `visit_Name` (graph.py:2673), `__pyc_fspath__`, `__getitem__`, `cl` (graph.py:682) |

shedskin calls `copy.deepcopy` on AST nodes at graph.py:696, 1479, 2262 and 2730. Next: why a copied
`Constant` holds up to 7 types, on the state of pass 72 (it needs a checkpoint run; `f1` took none).
A small recursive copy does not reproduce it: its analysis succeeds, and it hits
[276](closed/276-recursive-copy-of-nodes-with-mixed-constants.md) in codegen instead.

**The boxing group is the copies** (2026-12-29, checkpoint run `sf1`: `f1` repeated, violation counts equal
through pass 73, checkpoints before passes 72 and 74; traces `vcon`, `why`). At pass 72 `Constant` has
twelve CreationSets. Two hold no value, eight hold one type each, and two hold all 7: #47219 and #57094,
both made only in `Constant.__pyc_deepcopy__`. Constants that are not copies are clean.

- The method has 18 contours. The receiver of each holds 8 or 9 kinds of `Constant` together. The body makes one new
  object and stores the copy of `self.value` in it, so the new one holds every type. 13 of the 18 also
  take #57094 as a receiver, 12 take #47219: mixed copies are copied again.
- The callers cannot be told apart to fix it: one call site passes all 8 or 9 (27 or 28 node classes in one
  field), and that is so in each of them. The contour has to be split by what its receiver holds, one call
  fanning out to several contours.
- Route 4 sees the demand on both and declines: `KEY sets=398 groups=1`, `NO OWNER reached`, `[esblock]
  candidates=0`. Not the futile ledger (it is empty), and not for want of sharing (16 of the 18 have more than one
  live in-edge, up to 853). Its walk follows the NEW object back to its creation point and ends there; the
  mix comes in through the receiver, by way of the value stored.
- The nearest existing step, `partition_own_self`, partitions by CLASS, and `record_class_partition`
  returns when the formal holds one class. These are several CreationSets of one class.
- A small program with the same shape does reach the wanted state: one call with three kinds of constant is
  bound to three `__pyc_deepcopy__` contours, one each. Which step gives it that, and why it does not here,
  is not known yet. It is then refused by [276](closed/276-recursive-copy-of-nodes-with-mixed-constants.md).

The `visit` group has a like shape: the contours with several node classes (all 28, or `{Call, Constant}`,
or `{Return, None}`) have one or two in-edges each. There the parts are classes, which the class partition
exists for; why it does not hold for these contours is open.

**The context-matched walk could fail to end** (fixed 2026-12-29, `heap_pts` in `fa.cc`). A 70-line program that
copies leaves of a tree and puts them back did not finish in 90 seconds, at 193 contours. `heap_pts` ("which objects
of this container can this variable hold?") is memoized per call context, and recursive readers have thousands: 42
pairs of variable and container were asked 40,000 times, 3 in 4 past the 4000-state bound, whose answer is "any
object". After 16 such answers for a pair the rest of the pass now gives it at once. Test: `copies_substituted_back`.

**Why the copied Constants never separate** (2026-12-29, experiments on the state of pass 72 by plugin; `pcs*.cc` on
`b`). The per-object split of a formal (`per_cs_formals`, UNTAGGED_DISPATCH) is the step that would do it, and it
never acts:

- It needs an idle pass, and TYPE_CONFL acts in every one from 60 to 72. The stall guard's extra pass (the experiment
  in the shedskin tree) then goes to VIOLATION.
- It is skipped when any CreationSet with two creation points holds two of the values. For all 18 contours 18
  unrelated ones do (8 lists, the two mixed Constants, ...), and route 4 declines them.

Forced at pass 72, it gives 7 contours of one kind each, and boxing errors go from 60 to 11. Then a second problem:
calls that passed one mixed Constant now pass the other, which no contour's filter takes (2154 `illegal call argument`
errors, 2239 in all). `repair_filtered_edge_coverage` exists for that and also waits for an idle TYPE_CONFL. The jump
of `f1` at pass 75 begins with the same errors on the same lines. Repairing every pass from the plugin does not
settle: each new contour's copies get a new CreationSet, which needs a contour (errors 419, then 2800). Sending a
newcomer to the contour for its kind does not either.

**A small program does the same thing**, on the committed compiler: a tree of `B(left, right)`, `U(x)` and `C(value)`
built in a loop, deep-copied, with `c.left = copy.deepcopy(c.right)`, then walked. TYPE_CONFL mints one contour and
CS_DEF_PARTITION one CreationSet of `U` or `B` in every pass up to the limit of 200 (`U#2240, #2245, #2250, ...`), the
violations grow by about 1.5 a pass, and the first error is `illegal call argument type expression illegal: C`. Here the
ladder keeps TYPE_CONFL busy, and the repair and the per-object split starve behind it. Shedskin's passes 60 to
72 are NOT this ladder (checked below). A late split alone is
harmless: 7 of 8 small programs recover when it is held back 25 passes.

**That ladder is fixed, and it is not shedskin's** (2026-12-29). `copy_source_cs` sent a copy back to its source's
CreationSet only when the source had ONE of the class. Two classes that hold each other gave a new `U` and a new `B` in
turn, each holding all the earlier ones and itself, so no copy ever went back.

- *The fix.* Among several, the copy goes to the oldest CreationSet that holds, by structure, all it stores. The
  comparison is coinductive (`cs_simulates`: a pair met again is assumed), memoizes failures and is bounded; without the
  memo it was exponential. A parent that is older and equal keeps its copy, or two equal ones pass it back and forth.
- *A second demand.* A copied field that cannot be represented names the formal its copy reads, when that formal holds
  two or more CreationSets of the class that are each representable in the field and differ. It asks the content itself,
  so no dispatch on the copy is needed. Without the "representable and differ" part, 2 of 30 random programs that
  compiled were refused; run only when nothing else acted, it starved and fixed none of the 7 small programs.
- *Measured.* The small programs settle in 16 to 28 passes instead of 200. 30 random copy programs under `--strict`: 11
  match CPython, 19 refused, 0 wrong (before: 9, 20, 1). The 300 random visitors and the corpus, default and `--strict`,
  are the same program by program. Tests: `copied_classes_that_hold_each_other`, `copied_nodes_of_mixed_values`,
  `copied_mixed_values_read`.

Shedskin (run `lf2`, an earlier version of the fix with a broader second demand) has the same error counts as before
through pass 72, 134 there: something else keeps TYPE_CONFL busy, and the second demand waits for it. With that wait
removed, from the state of pass 72:

| pass | errors | boxing | illegal call argument |
|---|---|---|---|
| 72 | 134 | 60 | 7 |
| 74 | 452 | 20 | 365 |
| 77 | 2577 | 9 | 2501 |
| 78 | 2798 | 0 | 2731 |
| 79 | 3128 | 0 | 3061 |

So the split removes every boxing error, and what is left to fix is the calls it leaves without a contour that takes
their argument. They are on the class lines of `ast.py` (`IfExp`, `Slice`, `DictComp`, `Call`, ...).

**A copy kept its source's version** (fixed 2026-12-30, code generation only). Where the source of a copy could be one of
several versions of a class, `_CG_prim_copy_any` copied its bytes and left the new object with the source's type tag. No
copy got its own method slots, on either path, though the dispatch plan reads them as installed
(`cg_new_to_val_map` has the entries). So copying a copy, or testing its class, could run another version's code: a
random copy program crashed on LLVM under `--strict`, and matched on C. Both backends now stamp the tag and store the
slots as a constructor does, and the copy is allocated at least the size of its own version. Test:
`copied_copy_keeps_its_version`, which fails on LLVM without the fix.

**Calls on copies of several types (2026-12-30).** A call whose receiver's concrete type picks the version is no longer
refused ([277](277-one-receiver-reaches-two-versions.md)).
