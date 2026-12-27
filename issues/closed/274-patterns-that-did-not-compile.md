# 274 — patterns that did not compile: `as`, captures in `|`, `case 1, x`, `int(n)`, `m.C(...)`

**Status:** closed 2026-12-26; found the same day with
[273](273-a-match-guard-runs-when-its-pattern-does-not-match.md).

## Symptom

| pattern | before |
| --- | --- |
| `case ("n" \| "s") as d` | syntax error |
| `case [0, a] \| [a, 0]`, `case 3 \| _` | refused |
| `case 1, x:` | syntax error |
| `case int(n)` | refused |
| `case m.C(x=v)` | `v` is not defined; without a capture, a `C` was built and compared, silently |

## Fix

- Patterns are parsed as expressions, so python.g takes `PATTERN as name` wherever a sub-pattern
  can stand. Outside a pattern it is refused when names are resolved.
- `as` records one more binding. Each alternative of an or-pattern leaves its bindings in
  temporaries the whole pattern then binds. Alternatives that bind different names, and one that
  makes the rest unreachable, are refused as in CPython.
- For `bool`, `bytes`, `dict`, `float`, `int`, `list`, `set`, `str` and `tuple`, one positional
  sub-pattern matches the subject itself.
- The class of a class pattern is looked up through modules.

## Not covered

`case int(real=3)`: an attribute of a builtin.

## Verification

`tests/match_as.py`, `match_builtin_class_value.py` and `match_class_in_module.py` match CPython on
both backends.
