# 273 — a `match` guard runs when its pattern does not match

**Status:** open. Found 2026-12-26 with
[272](closed/272-library-code-runs-on-after-an-exception.md). Silent.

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

## Verification

The program above matches CPython on both backends, with captures in the pattern too.
