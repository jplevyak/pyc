# 218 — a list index needs a bounds check that costs nothing where the index is in range

**Status:** open. Filed 2026-12-04, split out of
[179](179-sequence-index-out-of-range-does-not-raise.md) when the
straightforward check was measured too expensive. `tuple`, `str`, `bytes`
and `bytearray` raise `IndexError` since 2026-12-04; `list` does not.

## Symptom

```python
l = [1]
print(l[len(l)])       # CPython: IndexError.  pyc: whatever follows the element
l[5] = 2               # CPython: IndexError.  pyc: writes past the buffer
```

A silent wrong answer (a read) or memory corruption (a store), both
backends, every mode. `tests/sequence_index_out_of_range.py` keeps its
`.known_issue` for the list line, and `tests/empty_container_elem.py`
(ifa/072, `x = []; x[0]`) keeps its own: with the check it compiled and
failed as CPython does.

## What was tried, and what it cost

The check other sequences use, in `__pyc__/04_sequence.py`:

```python
def __getitem__(self, key):
    n = __pyc_primitive__(__pyc_symbol__("len"), self)
    if key >= n or key < -n:
        raise IndexError("list index out of range")
    return __pyc_primitive__(__pyc_symbol__("index_object"), self, key)
```

(and the same in `__setitem__`). It is correct: `make test` passed on both
backends, and the 179 and ifa/072 fixtures flipped to PASS. But measured
against `11b8ce6b`:

| | before | with the list check |
| --- | --- | --- |
| timsort run | 8.2 s | 11.8 s (+44 %) |
| score4 run | 32.2 s | 44.5 s (+38 %) |
| corpus run wall (sum) | 1251 s | 1390 s (+11 %) |
| corpus compile wall (sum) | 1262 s | 1443 s (+14 %); othello3 253 -> 334 s |
| softrender | compiles | `cannot resolve the call to '__getitem__'` (12 `list.__getitem__` candidates, ifa/102) |

The same tree without the list check (tuple, str, bytes and bytearray
checked) runs timsort in 8.2 s and score4 in 29.6 s, and compiles
softrender. So the cost is the list check alone.

## Why

`list.__getitem__` was one primitive. `simple_inlining` (ifa/optimize/
inline.cc) inlines a function that is a single send or a chain of
primitives, so every `l[i]` became the primitive in place, and there was
no call to dispatch. The `if` makes `__getitem__` a function with a branch,
which that inliner does not take:

- every `l[i]` is a real call, followed by an exception check (`list.
  __getitem__` can now raise, so issues/175's fold keeps it). clang
  inlines most of the calls, not all: 28 of timsort's 132 stayed calls;
- a call is dispatched, and softrender's line 95 reaches 12 contours of
  `list.__getitem__` (lists whose elements differ, ifa/156's int/float
  rows) that no class tag tells apart. The inlined primitive never had to.

## Plan

The goal: `l[i]` raises `IndexError` out of range, `list.__getitem__` stays
a primitive chain the IF1 inliner removes (so it is never a call, and never
dispatched), and an index the analysis can prove in range pays nothing.

### Phase 0 -- attribute the 44 % before building anything

The measured cost has two parts that the first attempt could not separate,
and the design depends on which one dominates:

- **(a) the compare.** A codegen-only bounds test in `index_object` /
  `set_index_object` on a list (C and LLVM), trapping on failure, with no
  FA change and no exception check. This is the floor any correct design
  pays at an unproven site.
- **(b) the exception check after the subscript.** `list.__getitem__`
  counted as raising (so issues/175's fold keeps the check after every
  `l[i]`: a global load and a branch), with no compare.

Measure both on timsort and score4 against the HEAD numbers above (8.2 s,
32.2 s), each alone. **Stop condition:** if (a) alone costs more than 5 %
on either, the compare itself is the problem, and phase 2 (the fold) has
to land with phase 1, not after it; say so in this issue before going on.
If (b) dominates, phase 1's direct-to-handler lowering (below) is the part
that matters.

**Measured 2026-12-04 (C backend, each binary alone, mean of two runs):**

| | timsort | score4 |
| --- | --- | --- |
| base: `5c1b0efc`, list unchecked | 8.0 s | 30.1 s |
| (a) compare only, trapping | 8.9 s (+11 %) | 31.4 s (+4 %) |
| (b) exception check only | 8.2 s (+2 %) | 33.5 s (+11 %) |
| (a) + (b): phase 1 with no fold | 9.2 s (+15 %) | 34.7 s (+15 %) |
| the Python-level check of `f2bc742d`'s first attempt | +44 % | +38 % |

How the variants were built, all throwaway:

- (a): codegen emitted `_CG_norm_idx_chk` (a compare that
  `__builtin_trap()`s) in place of `_CG_norm_idx` for a list
  `index_object` / `set_index_object` whose node's source file is not
  `__pyc__` -- after inlining, that is exactly the ones that came from
  `list.__getitem__` / `__setitem__`; the iterator's own reads stay in
  `__pyc__` code. 152 sites in timsort, 59 in score4.
- (b): `Fun::can_raise` (`compute_fun_can_raise`) and
  `EntrySet::can_raise` (`compute_es_can_raise`) seeded for those two
  methods, so both exception-check folds keep the check after every list
  subscript and the bit reaches callers. Exception reads went 374 -> 525
  in timsort and 23 -> 89 in score4.

Noise: score4's base ran 29.4 s and 30.8 s.

**Both stop conditions fired.** The compare alone costs timsort 11 %, over
the 5 % line, so phase 2's fold lands WITH phase 1, not after it. In score4
the exception check is the larger part (11 % against 4 %), so phase 1's
direct-to-handler lowering, which removes the reload of `__pyc_exc__` after
a subscript, is worth building, not optional. Moving the check into a
primitive alone recovers most of the cost: +15 % on both against the
Python-level check's +44 % and +38 %. The rest is the fold's job.

### Phase 1 -- the check in a primitive, so `__getitem__` stays inlinable

A new primitive, `checked_index_object(self, key, raiser)` (and
`checked_set_index_object`), used only by `list.__getitem__` and
`list.__setitem__`. The many internal `index_object` uses (`__list_iter__`,
the unrolled tuple methods in python_ifa_main.cc, bytearray) are in range
by construction and keep the unchecked one.

- **FA.** The transfer function is `index_object`'s, plus a call of
  `raiser`: a builtin `def __pyc_index_error__(): raise IndexError("list
  index out of range")` passed as an argument, applied the way
  `P_prim_apply` applies its function (`all_applications`, fa_prims.cc).
  That gives the contour a real out-edge to a contour that can raise, so
  `compute_es_can_raise` marks it, the `IndexError` CreationSet exists,
  and issues/175's check after the subscript is kept. No new FA concept:
  a call edge FA already knows how to make.
- **Codegen (C and LLVM).** Compare with the length; on failure call the
  raiser (a cold, out-of-line call) and yield a zero of the element type;
  otherwise read. The check after the subscript routes the exception.
- **Inliner.** Confirm `match_prim_chain` / `prim_chain_substitution_safe`
  (ifa/optimize/inline.cc) accept the chain; it is still primitives only.
  **Stop condition:** softrender must compile and `list.__getitem__` must
  leave no out-of-line calls in timsort's binary; if the chain is refused,
  fix the inliner's test rather than move the check back into Python.

If phase 0 says (b) dominates: lower the exceptional edge directly. The
check after a subscript whose callee is this primitive tests the
primitive's own failure (a local flag the compare sets) instead of
reloading `__pyc_exc__`, so the normal path has no global load. Measure
before and after; drop it if it buys nothing.

### Phase 2 -- fold the check where the index is provably in range

First measure what to fold: count the corpus's `list` subscript sites by
shape (index from `range(len(l))` / `range(n)` with `n = len(l)`; a
`while i < len(l)` guard; a constant; anything else), weighted by
execution where a profile is cheap. **Stop condition:** if the provable
shapes cover less than half of the hot sites in timsort and score4, the
fold is not where the cost goes back; report that instead of building it.

The fold itself, for the shapes that pay: the index's range is known and
the list's length cannot change in between (no store, append, pop or call
that can reach the list inside the loop). Then the primitive becomes
`index_object`, and the exception check after it folds as for any callee
that cannot raise. Where this lives (an FA fact on the index AVar, or a
post-FA pass beside `exc_check_fold`) is decided by the phase 2
measurement, not now.

### Phase 3 -- land

Remove the two `.known_issue` files. Measure timsort, score4 and the corpus
(`check`) against `11b8ce6b` and against this issue's numbers. Done when
verdicts are unchanged, softrender compiles, and run and compile wall are
within noise, or the remaining cost is written here with the reason it is
irreducible.

A flag to omit the check is not a fix: it would be an accommodation
([171](closed/171-permissive-accommodations-must-be-flagged-and-non-strict.md)).

## Verification

`tests/sequence_index_out_of_range.py` and `tests/empty_container_elem.py`
pass on both backends; timsort and score4 within noise of `11b8ce6b`;
softrender compiles; corpus verdicts unchanged.
