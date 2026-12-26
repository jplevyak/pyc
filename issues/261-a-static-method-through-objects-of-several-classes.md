# 261 — a static or class method called on objects of several classes is refused

**Status:** open. Split 2026-12-25 from
[255](closed/255-a-bound-method-kept-in-a-variable-from-one-of-several-classes.md). Refused, not
a wrong answer.

## Symptom

For `for o in [A(), B()]: print(o.g(1))`:

| `A.g` | `B.g` | result |
|---|---|---|
| static | static | refused: "'B' is blind-cast to 'A'", a slot elided in one class only |
| static | ordinary | refused by the analysis |
| class method | class method | refused: illegal primitive argument type `cls` |

## Verification

Each row matches CPython on both backends.
