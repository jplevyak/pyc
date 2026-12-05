# 218 — a list index needs a bounds check that costs nothing where the index is in range

**Status:** open. Filed 2026-12-04, split out of
[179](closed/179-sequence-index-out-of-range-does-not-raise.md) when the
straightforward check was measured too expensive. Every sequence raises
`IndexError` since 2026-12-04, `list` included (`bb49a829`). Corpus run and
compile wall are within 1 % of no check (`6c1bfc55`). What keeps this open:
timsort on the C backend is still about 11 % slower than with no check
(7.79 s against 8.64 s; LLVM about 3 %), and score4 on C about 5 %. The
iterator is not where it goes (measured; Phase 1). Where it does go is
unmeasured.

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

**Built 2026-12-04, not landed.** Correct on both backends; too slow to land
without phase 2, which is blocked (below).

- `index_object_checked` / `set_index_object_checked` (ifa/if1/prim.cc)
  share their base primitive's `index`, so every analysis that switches on
  it treats them as the base operation; `Prim::raiser` marks the trailing
  rval as the function to apply, and `prim_operand_end` is what operand
  loops ask. FA applies the raiser (`apply_prim_raiser`, fa_prims.cc), so
  the send has a real call edge, its contour can raise, and the check
  after the subscript is kept. dead.cc keeps a raiser primitive live and
  its operands live; `virtual_cg_is_const_folded_send` never folds one.
- The inliner's single-send matcher accepts a raiser primitive and carries
  the raiser operand like a constant (`is_raiser_rval`), so
  `list.__getitem__` is still inlined: timsort has 177 checked sites and
  no out-of-line `__getitem__` call.
- Codegen (C and LLVM) compares with the length -- the list header's, or
  a fixed-length list literal's field count -- and on failure calls the
  raiser and yields zero.
- `list.__getitem__` and `__setitem__` raise CPython's two messages
  through `__pyc_list_index_error__` / `__pyc_list_assignment_index_error__`.
  The list iterator still reads through the checked `__getitem__`: an
  unchecked iterator method changed which contours FA shares and
  `tests/bytes_from_list.py` stopped typing, a latent FA gap filed as
  [ifa/215](../ifa/issues/closed/215-a-primitive-argument-violation-is-not-backtracked.md).
  ifa/215 closed 2026-12-04: a type violation now backtracks to the merged
  CreationSet, and with the unchecked iterator method bytes_from_list
  types. **Measured, and not taken (2026-12-04):** with the iterator on an
  unchecked `__pyc_getitem_in_range__`, `make test` passed (623/0 both
  backends; two call-count goldens fell by the raiser call), but timsort
  did not get faster. Medians of 5, interleaved:

  | | no list check | checked iterator (`5bce80a2`) | unchecked iterator |
  | --- | --- | --- | --- |
  | timsort, C | 7.79 s | 8.64 s | 8.75 s |
  | timsort, LLVM | 7.76 s | 7.97 s | 8.03 s |

  The 7 % this was once worth was measured before the out-of-range arm
  stopped rejoining and before the C branch hint; those took what the
  iterator's check cost. The iterator keeps the checked read, and the
  library has no unchecked entry point.

`make test` green on both backends (622, 0 failed);
`sequence_index_out_of_range` flips to PASS. `empty_container_elem`
(`x = []; x[0]`) still fails to compile: the read now raises at run time,
but FA types it as the empty element, and treating a checked read of an
empty element as one that only raises would be unsound (an append later in
a loop, which that gate would hold back, can be what fills the list).

| | base (no list check) | phase 1 |
| --- | --- | --- |
| timsort run | 7.9 s | 9.4 s (+19 %) |
| score4 run | 29.8 s | 38.2 s (+28 %) |
| corpus run wall (sum) | 1254 s | 1307 s (+4 %) |
| corpus compile wall (sum) | 1266 s | 1350 s (+7 %); othello3 256 -> 311 s |
| corpus verdicts | | all 77 unchanged |
| EntrySets / CreationSets | 36564 / 152073 | 36729 / 152457 |

Sweeps: `check__default__11b8ce6b+58ecd7a9` (base) and
`check__default__f3c5e32d+df43bd23` (phase 1). Both programs' outputs
are identical but for their TIME lines. Declaring the raisers
`__attribute__((cold))` measured within noise and was dropped.

The cost is more than phase 0's +15 % for both. Phase 0's variants did not
check the iterator's reads (they were in `__pyc__` code); phase 1 does.

### Phase 2 -- fold the check where the index is provably in range

**Stop condition fired, 2026-12-04, before building anything.** The hot
list subscripts of both programs are none of the provable shapes:

- score4: `board[y][x]` with `y`, `x` from `range(HEIGHT)` /
  `range(WIDTH)`, and `counters[score + 4]` with a data-dependent index.
  Proving the first needs each list's LENGTH tracked as a value
  (`[0] * 9`; a comprehension over `range(HEIGHT)`), which pyc does not
  do; the second is unprovable.
- timsort: gallop and merge cursors, `list_[base + hint + offset]`,
  `tmp[cursor1]`, `list2[base2 + offset]` in `array_copy`.

So the fold as planned buys back nothing measurable. What remains:

**Try 1, 2026-12-04: the reload goes to the out-of-range arm. Built, and
it buys almost nothing.** `cg_raiser_exc_reload` (codegen_common.cc) finds
the exception check's reload of `__pyc_exc__` directly after a checked
subscript (the move, `isinstance(t, None)` and the `exc_check` IF in
sequence, the temp used once). The subscript's emitter takes it over: the
in-range arm sets the temp to null, the out-of-range arm calls the raiser
and then reloads (C: `t = 0; if (oob) { raise(); t = g; } else read`;
LLVM: a phi at the guard's join), and the move is skipped. clang then
folds the check on the in-range path, which no longer loads the global.
Correct on both backends, `make test` green (622, 0 failed). It covers
152 of timsort's 177 checked sites and 59 of score4's 62.

| | phase 1 | try 1 |
| --- | --- | --- |
| timsort run (median of 3) | 9.94 s | 9.90 s |
| score4 run (median of 6) | 39.3 s | 38.3 s (−2.5 %) |

Same tree and compiler, the lowering switched off by a temporary env
check; the machine was loaded (load average 4–8), so score4's −2.5 % is at
the edge of noise. So phase 0's 11 % "exception check" for score4 was not the reload
after the subscript. What it measured is the `can_raise` bit reaching
callers: a function that contains a list subscript can now raise, so
every call to it gets a check. In try 1's output, score4 still reloads
`__pyc_exc__` at 42 sites outside the out-of-range arms, and timsort at
387. Those checks after calls are what's left to attribute.

**The iterator's read, measured 2026-12-04 (throwaway).** The C backend
emitted the unchecked read for checked sites from `__pyc__` code: either
the list iterator's `__next__` alone (one site in each program), or every
`__pyc__` site, which is phase 0's split (25 in timsort: the iterator,
`append`, `__eq__`, `sorted`'s `__pyc_isort__` / `__pyc_symmerge__` /
`__pyc_swaprange__`; 3 in score4). Interleaved runs; the machine was loaded
(load average 3–8):

| | try 1 | iterator unchecked | all `__pyc__` sites unchecked |
| --- | --- | --- | --- |
| timsort (median of 5) | 10.20 s | 9.49 s (−7 %) | 9.55 s (−6 %) |
| score4 (median of 4) | 38.3 s | 38.2 s | 38.3 s |

- In timsort, the iterator's one read is worth about 7 %: the
  `sorted(timsort_object.list_)` in its check builds a list by iterating.
  The other `__pyc__` sites add nothing beyond that. That justifies fixing
  ifa/215 so that `__next__` can use an unchecked read.
- score4 is unchanged in both arms. Its phase-0-to-phase-1 gap (34.7 s ->
  38.2 s) is not the `__pyc__` sites. score4 loops over `range`, and its
  hot subscripts are its own, which both phase 0 and phase 1 check.
  Phase 0's (a)+(b) compare called `__builtin_trap()`, which cannot
  return. Phase 1 calls a raiser, which returns, so code after the
  subscript cannot assume memory is unchanged. Whether that blocks
  hoisting a row pointer or the list's length out of a loop is the next
  thing to test.

**The out-of-range arm that rejoins IS the cost, measured 2026-12-04
(throwaway, C backend).** On try 1's tree, the out-of-range arm either
called the raiser and then `__builtin_trap()` (so it never rejoins the
in-range path; the compare and the call stay), or only trapped (phase 0's
(a)). Interleaved runs:

| | try 1 (rejoins) | raiser, then trap | trap only |
| --- | --- | --- | --- |
| timsort (median of 3) | 10.09 s | 8.96 s (−11 %) | 8.82 s (−13 %) |
| score4 (median of 4, load average about 3) | 39.9 s | 35.5 s (−11 %) | |

The trap-only arm of score4 was also run, but only in a round at load
average 14, which is too noisy to report. In score4, "raiser, then trap"
was faster in all 4 of the quiet rounds.

So what costs is the out-of-range path flowing back into the in-range
one, not the compare and not the cold call. Once a call that may write
any memory can reach the code after a subscript, clang must reload
around it. Line 25 of score4, `board[y][0] + board[y][1] +
board[y][2]`, then reads `board[y]` and its length three times instead of
once. With the arm never rejoining, the call is invisible to the in-range
path. That puts both programs about where phase 0's (a) put the bare
compare.

**This is the real direct-to-handler lowering, and it is what lands.**
Try 1 moved only the reload. The out-of-range arm must also call the raiser
and jump straight to the exception check's propagate arm (the false
successor of the `exc_check` IF that `cg_raiser_exc_reload` already
finds), instead of joining. In C, that is a `goto` to a label emitted at
that arm. In LLVM, it is a branch to its block. Where no check follows
(`cg_raiser_exc_reload` is null: builtin code, a folded check), the
out-of-range arm still has to go somewhere that does not rejoin: the
function's own exception exit.

**Built 2026-12-04, both backends.** After calling the raiser, the
out-of-range arm leaves one of three ways (cg.cc `c_oob_begin` /
`c_oob_arm`, cg_emit_llvm.cc `emit_list_bounds_guard`):

- **direct:** `cg_raiser_exc_check_if` (codegen_common.cc) names the
  exception check that follows, if that IF is emitted with both arms. The
  arm jumps to its propagate arm. In C, that is `goto Lx<id>`, to a label
  write_c_pnode puts at the top of the `else`, before the edge copies. In
  LLVM, it is a branch to the IF's false edge block, which the guard
  creates and emit_block_terminator reuses. The in-range arm keeps try 1's
  null reload.
- **return:** the function has no live exception check
  (`cg_fun_has_exc_check`), so nothing in it can catch. Return at once,
  as for a raising call with no check after it (ifa/049).
- **rejoin**, with the destination zeroed: any other shape, or a
  generator or async function.

Every checked site in both programs takes one of the first two: timsort
152 direct and 25 return, score4 59 direct and 3 return. `make test` is
green (622, 0 failed, both backends; all 18 IR phases). The program
output is identical to try 1's. An out-of-range read in a function
called with no `try` anywhere ends as CPython does, `IndexError`, exit
status 1, on both backends.

Interleaved runs, medians of 3 or 4:

| | no list check (`f3c5e32d`) | try 1 | direct |
| --- | --- | --- | --- |
| timsort, C | 8.24 s | 10.03 s | 8.64–8.95 s (+5–9 %) |
| score4, C | 30.1 s | 37.6 s | 34.3–34.8 s (+14–16 %) |
| timsort, LLVM | 8.08 s | | 8.33 s (+3 %) |
| score4, LLVM | 33.3 s | | 34.8 s (+5 %) |

The C ranges are two sessions; the baseline was only in the second. Each
round, direct beat try 1 (4 of 4 on both programs). One LLVM timsort run
of 13.0 s is left out as an outlier.

Corpus `check` sweep `check__default__f3c5e32d+5e995080`: all 77
verdicts, EntrySets and CreationSets are identical to the base
(`11b8ce6b+58ecd7a9`) and to phase 1. The only stdout difference is
othello2, the same as in both. Sums of the sweep's own wall times:

| | base | phase 1 | direct |
| --- | --- | --- | --- |
| corpus run wall | 1254 s | 1307 s | 1307 s |
| corpus compile wall | 1266 s | 1350 s | 1378 s; othello3 256 -> 311 -> 264 s |

The sweep runs programs in parallel and records whole seconds, so
single-program times in it are noisy. Its chull reading (29 -> 40 s,
+38 %) timed alone over five interleaved rounds is 32.0 s against 33.4 s
(about +4 %).

What remains is mostly the C backend's score4, at +14–16 %, against
LLVM's +5 % for the same checks. That gap is the next thing to look at:
the same compare costs three times as much in C.

**The C backend's score4 gap: clang thought the loops after the first
were cold, 2026-12-04.** It was neither the compare nor the check. In the
checked build, clang stopped inlining five of `score_board`'s ten
`range.__iter__` calls (`-Rpass-missed=inline`: cost 45 against the
cold-call-site threshold 45, where the base build inlined all ten at
threshold 225). So in the later loop groups, each range iterator
escaped and was not broken into scalars, and every iteration went
through memory. The cause is clang's block-frequency estimate, read with
`opt -passes='print<block-freq>'` on the IR captured with
`-mllvm -print-before=inline -mllvm -print-module-scope`. The inner-loop
call site that sits at frequency 31 in the base build was at 1.8, the
next group's at 0.06, the last at 0.0002. Two things drained the loops:

1. **An exception check that could not fire, with no branch hint.**
   `counters[score + 4] += 1` lowers to `__getitem__`, check, `+`,
   check, `__setitem__`, check, all under one AST (PY_augassign).
   `exc_check_fold` asked `call_info(f, ast)`, every callee under that
   AST, and saw `list.__getitem__`/`__setitem__`, which can raise. So
   the check after `int + 1` was kept: a load of `__pyc_exc__` and a
   branch to the function's exit, which clang reads as an ordinary
   1-in-32 loop exit, once per inner iteration. Fix:
   `exc_check_region` (exc_check_fold.cc) asks about the code the check
   guards. It walks back through single-predecessor nodes to the
   previous check's true arm, or to the function's entry. Every send on
   the way must have only non-raising callees, and nothing may store
   into the slot. A join, an unresolved send, or a registered primitive
   (`P_prim_primitive`: a C call can resume a generator, whose `raise`
   reaches no `Fun::can_raise`; tests/generator_yield_from.py caught a
   first version that did not exclude it) falls back to `call_info`.
   Exception reloads: score4 42 -> 35, timsort 387 -> 212. On
   generator_yield_from, the new test keeps two checks the old one
   folded; that is the conservative direction.
2. **`__builtin_expect`'s 2000:1 is too weak in a nested loop.** clang
   multiplies trip-count estimates (about 31 per level), so six checks
   in score_board's doubly nested loop read as more than one exit per
   call of the function. The C backend now emits
   `_CG_idx_oob_unlikely`, which is `__builtin_expect_with_probability`
   at one in a million, close to the LLVM backend's 1:2^20.
   With both, all ten `range.__iter__` calls are inlined.

Interleaved runs, median of 3; load average 19–24 at the start, so LLVM
especially is noisy:

| | no list check | committed (`bb49a829`) | this fix |
| --- | --- | --- | --- |
| score4, C | 30.0 s | 38.5 s | 31.6 s (+5 %) |
| timsort, C | 8.14 s | 8.48 s | 8.55 s (+5 %) |
| score4, LLVM | 33.5 s | 33.9 s | 35.5 s |
| timsort, LLVM | 8.02 s | 7.96 s | 8.09 s |

All three fixed score4 C runs beat all three committed ones. The fix's
LLVM score4 runs spread 33.0–36.9 s and overlap the committed ones; this
does not show a change there.

Corpus `check` sweep `check__default__bb49a829+613ab9b6`: all 77
verdicts, EntrySets and CreationSets are identical to the committed
tree; the only stdout difference is othello2, as before. Sums of the
sweep's wall times:

| | no list check | committed | this fix |
| --- | --- | --- | --- |
| corpus run wall | 1254 s | 1307 s | 1262 s |
| corpus compile wall | 1266 s | 1378 s | 1276 s |

`make test` green, 622/0 on both backends, all 18 IR phases.

- **Lower the exceptional edge directly** (phase 1's option above): the
  oob arm goes to the handler instead of the caller re-reading
  `__pyc_exc__` after every subscript. Phase 0 put score4's exception
  check at 11 %.
- **A length and index-range analysis**: list lengths as abstract values
  on CreationSets, plus induction-variable ranges. A new analysis, sized
  as its own issue.
- **Land at this cost**, for CPython semantics.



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
