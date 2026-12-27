# 270 — several builtin classes in one variable

**Status:** open. Found 2026-12-26 with [269](closed/269-builtin-classes-as-function-values.md).
A refusal, not a wrong answer.

## Symptom

```python
for f in (int, float): print(f("2"))
for f in [str, repr]: print(f(2))
```

`codegen: the dispatch of '__coerce__' has no arm for receiver type(s) int64, float64: no tag
compare, None test or direct call`. The same with two user classes works
([258](closed/258-calling-a-class-taken-from-a-list.md)).

## Cause

A user class value is a pointer whose tag the call can test. A builtin class value is an odd
integer (`cg_builtin_class_value`, cg.cc), and `int` and `float` have none, so there is nothing to
test.

## Proposed fix

Give every builtin class a value the dispatch can compare, on both backends. A mix with functions
(`[str, repr]`) needs the same test beside the one for a function value.

A result that differs by class (`{"i": int, "s": str}`) stays a union of basic types where the
program uses it as one, and is refused for that.

## Verification

The two programs above match CPython on both backends.
