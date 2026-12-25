# 248 — an inlined function could run its prints in reverse

**Status:** closed 2026-12-24. Found 2026-12-24 while testing
[201](201-list-layout-tuple-at-a-computed-format-segfaults.md). Wrong output on the LLVM
backend; C that does not compile on the C backend.

## Symptom

```python
def f(a):
    print(a)
f(5)
f(())       # LLVM: the newline came before "()"
```

The C backend wrote `t0 = _CG_writeln();`, which clang refuses because the function returns
`void`.

## Cause

Two defects in `ifa/optimize/inline.cc`.

- `match_prim_chain` read a callee's sends from `fa_all_PNodes` as if that were execution
  order. `collect_Vars` rebuilds the list backwards from the exit after each inlining pass,
  so from the second pass on the chain was reversed. A chain whose sends feed one another
  then failed the "reads only earlier results" test and was left alone; one whose sends are
  independent, such as two prints, was spliced in the wrong order.
- `inline_prim_chain` marked each intermediate result live, including one the callee never
  reads and that has no C value.

## Fix

`straight_line_body` walks the callee from entry to exit, through folded branches, and the
matcher takes the sends in that order. An intermediate keeps the liveness it had in the
callee. Dependent chains now match in the later passes as well, so some small functions
inline that did not before.

Test: `tests/inline_prints_in_order.py`.
