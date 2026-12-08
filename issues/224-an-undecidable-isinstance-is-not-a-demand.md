# 224 — an `isinstance` codegen cannot decide is refused, not a demand

**Status:** open, filed 2026-12-08 for
[196](196-compiling-shedskin-with-pyc.md). It decides whether shedskin's
reads of `ast.Constant.value` compile as written or need a sub-out
(196's Step 2).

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

pyc refuses it at compile time:

```
codegen: isinstance(x, str) cannot be decided at run time: x is {int64, str},
and 'str' carries no class tag to test. pyc refuses it rather than fold the
test to False (issues/173)
```

(`codegen_common.cc`, the refusal in the `isinstance` decision.)

The same function with `return len(n.value)` in the branch compiles and
matches CPython ([closed/223](closed/223-dispatch-on-an-argument-every-clone-folded.md)'s
test). There the `len` call on `{int, str}` is an unresolvable dispatch, a
demand, so route 4 splits `A` per value type and `f` per receiver
CreationSet, and each contour's `isinstance` folds. The `isinstance`
alone raises no demand, so `f` stays one contour and codegen meets the union.

## Why it should be a demand

AGENTS.md: a demand is something observing a distinction and being unable
to proceed, and a dispatch that cannot resolve statically is one. An
`isinstance` whose operand mixes untagged types is the same: the test
observes the distinction and codegen cannot implement it. ifa/102 says a
condition codegen detects is a refusal or a demand; this one is only a
refusal today, and the split that resolves it already exists (route 4,
`UNTAGGED_DISPATCH`, `fa.cc`, extended to receivers in
[closed/222](closed/222-one-exception-class-with-two-field-types.md)).

## Plan

1. Raise the demand in FA at the `isinstance` primitive when its operand's
   type has an untagged member the class test accepts and another it
   rejects. Backtrack it as 222 does: the operand is a field read, so the
   confluence is the receiver's CreationSet (`A`), and the split is of the
   formal `n` per receiver CreationSet.
2. **Stop condition:** if the demand fires and `f` splits but the operand
   in each contour is still a union (the field's CreationSet did not
   split), the missing piece is route 4's partition of `A` by `value`'s
   type, not the demand, and this issue is restated around that.
3. Verify: the reproducer above under `--strict` on both backends, then a
   corpus `check` sweep (a new demand can split more than intended; ifa/146's
   non-monotone diagnostic applies).

## Unblocks

shedskin's `isinstance(node.value, str)` / `(int, float)` / `bytes` reads
(`ast_utils.py:59-69`, `cpp.py:2397`, `:2822`, `:3005`, `infer.py:127`)
without editing shedskin, once the `ast` bridge (196 Step 2) gives
`Constant.value` its per-object type.
