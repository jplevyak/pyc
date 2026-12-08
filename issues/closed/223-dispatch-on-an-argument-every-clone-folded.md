# 223 — a dispatch on an argument that every clone folded reads `null`

**Status:** closed 2026-12-08, the day it was filed. Found while planning
[196](../196-compiling-shedskin-with-pyc.md): the smallest program in the
shape of shedskin's `ast.Constant.value` reads compiled under `--strict` and
aborted at run time. Rule 1's worst class short of a wrong answer: a
run-time trap on a program the compiler accepted.

## Symptom

```python
class A:
    def __init__(self, v): self.value = v
def f(n):
    print(n.value)
for x in [A(1), A("s")]:
    f(x)
```

CPython prints `1` and `s`. pyc (both backends, `--strict` or not) compiled
it and aborted: `Assertion '!"runtime error: arity dispatch: no branch
matched"'`. The emitted test was

```c
if (((void*)(null) && (*(_CG_TypeObject **)(void *)(null) == &_CG_type_A_..._22769)))
```

## Mechanism

FA splits `A` by route 4 (one CreationSet per value type) and `f` into one
contour per CreationSet. Each `A`'s `value` is a literal, so each contour of
`f` folds `n.value` to a constant and stops reading `n`: its formal is not
live, and the clones take only the function value. Codegen chooses between
the clones with [219](219-class-values-type-and-getattr.md)'s
`poly_dispatch_class_plan`, which tests the ARGUMENT's class tag.

`mark_live_avars` (`ifa/optimize/dead.cc`) kept a polymorphic call's
dispatch operand live, but only `rvals[0]`, the callee value or receiver
(ifa/030). The argument the class plan tests had no other reader, so it went
dead, its producer (`__next__`'s result) was not stored, and its C name
printed as `null`. With non-constant values (`A(len(sys.argv))`) the
formals stay live and the same program worked, which is why the suite
never saw it.

## Fix

At a live call with several candidates, also keep live every argument
operand at which the candidates' formal TYPES differ. That is exactly what
any dispatch plan (class tag, tuple layout, arity) can test there, without
restating the plans in `dead.cc`. An argument where all candidates agree is
untouched, so this costs nothing where no plan reads it.

## Verification

`tests/dispatch_on_folded_argument.py` (`--strict`): the reproducer above
plus the `isinstance(n.value, str)`/`len` form, matching CPython on both
backends. `make test` green.

A related refusal is separate: `isinstance(n.value, str)` on its own, with
no call that forces `f` to split, is refused at compile time
([224](224-an-undecidable-isinstance-is-not-a-demand.md), closed the same day).
