# 254 — a binary or unary operator on a receiver of several classes is refused

**Status:** open. Found 2026-12-25. Refused, not a wrong answer.

## Symptom

```python
class E1:
    def __add__(self, x):
        return 1

class E2(E1):
    def __add__(self, x):
        return 2

for o in [E1(), E2()]:
    print(o + 2)
```

`cannot resolve the call to '__add__' (candidates: E1.__add__, E2.__add__): no dispatch plan
can tell the candidates apart at run time`. Unrelated classes give the same.

| refused | works |
| --- | --- |
| `o + 2`, `o * 2`, `o < 2`, `o == 2`, `-o` | `o.__add__(2)`, `o.__iadd__(2)`, `o[2]`, `len(o)`, `2 in o` |

The method is not at fault, since the explicit call works. The operator's call site is what
differs.

## Verification

Each row matches CPython on both backends.
