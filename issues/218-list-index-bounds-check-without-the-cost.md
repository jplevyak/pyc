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

1. **The check in the primitive.** `index_object` / `set_index_object`
   on a list compare with the length in codegen (`_CG_norm_idx` already
   normalizes; it is where the compare goes), and on failure call a cold
   runtime function that raises `IndexError`. `__getitem__` stays one
   primitive, so it is still inlined and never dispatched. FA must know the
   primitive can raise: the contour gets `raises`, and the `IndexError`
   CreationSet the raise builds must exist, through a call edge the
   transfer function adds (as a `__pyc_c_call__` cannot raise today: a C
   helper returns, and pyc code raises).
2. **Fold it where the index is in range.** The exception check after the
   subscript stays as long as the primitive can raise. `for i in
   range(len(l))` with no store to `l` in the loop is the common shape;
   proving `0 <= i < len(l)` there removes both the compare and the
   exception check. Measure what fraction of corpus subscripts the fold
   covers before building more of it.
3. Then remove the two `.known_issue` files, and measure timsort, score4
   and the corpus against `11b8ce6b`'s numbers above.

A flag to omit the check is not a fix: it would be an accommodation
([171](closed/171-permissive-accommodations-must-be-flagged-and-non-strict.md)).

## Verification

`tests/sequence_index_out_of_range.py` and `tests/empty_container_elem.py`
pass on both backends; timsort and score4 within noise of `11b8ce6b`;
softrender compiles; corpus verdicts unchanged.
