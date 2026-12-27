# 273 — a `match` guard runs when its pattern does not match

**Status:** closed 2026-12-26; found the same day with
[272](272-library-code-runs-on-after-an-exception.md). Silent.

## Symptom

```python
def f(v):
    match v:
        case 2 if ok(v): return "two"
        case _: return "other"
f(1)
```

CPython does not call `ok`. pyc does, so a guard that prints, counts or raises behaves
differently.

## Cause

The pattern's test and the guard are combined as two values, not as a branch
(python_ifa_build_if1.cc, the `match` lowering).

The same combination had three more effects, each silent or a refusal:

- A pattern that failed still bound its names: after `case [x, 2]` failed on `[5, 3]`, `x` was 5.
- `case A | B` and `case [A, B]` made every comparison, so a user `__eq__` ran more often.
- No exception check followed the comparison.

A property read by a class pattern (`P(y=2)`) did not compile: the pattern read the field.

## Fix

`build_pattern_match` takes what is left to do once its pattern has matched (`then`): the next
sub-pattern, and last the bindings and the guard. It is emitted inside the branch where the match
is known. Captures are only recorded until the whole pattern has matched. An or-pattern tries an
alternative in the branch where the ones before it failed. A property goes through its getter.

## Verification

`tests/match_*` match CPython on both backends.
