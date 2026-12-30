# 279 — LLVM: an `if` whose arms do nothing changed the answer of the code around it

**Status:** fixed 2026-12-30.

## Symptom

Silent, under `--strict`, on the LLVM backend only. The C backend was right.

```python
if isinstance(x, Tree) and isinstance(x.right, Leaf):
    pass
show(x)          # printed "other" for a Tree; other shapes crashed
```

Of 80 random programs made of such branches, 6 were wrong, two of them crashing.

## Cause

Nothing live depends on which way the inner `if` goes, so dead-code elimination marks it dead and its test is not
emitted. The emitter (`emit_block_terminator_core`) had two successors and no condition, and ended the block in
`unreachable`. LLVM may assume `unreachable` is never reached, so it concluded that the outer test had failed.

## Fix

A dead IF jumps to its first arm, with that arm's phi moves, as the C backend always did. Either arm is right: the IF
is dead exactly because no live code is control dependent on it.

## Verification

Test `if_with_empty_arms_drops_only_its_test` (`--strict`, both backends). The 80 random programs match CPython on
both backends.
