# 254 — a binary or unary operator on a receiver of several classes is refused

**Status:** closed 2026-12-25. Found the same day. One of the faults found beside it was a
**silent wrong answer**.

## Symptom

`for o in [E1(), E2()]: print(o + 2)`, where both classes define `__add__`, was refused: "no
dispatch plan can tell the candidates apart". So were `-o`, `o < 2` and `o == 2`, while
`o.__add__(2)` worked.

## Cause and fix

The call is dispatched on the object's class tag, through that class's method slot. Dead code
elimination keeps a slot only if something reads the attribute. `o.__add__` is such a read;
`o + 2` sends `__add__` directly and has none, so the slot was removed and no class had an arm.
`mark_live_avars` (`ifa/optimize/dead.cc`) now keeps the slot of the selector's name in every
class that reaches a call with several targets.

## Found beside it

- **An inherited `__iadd__` was hidden, silently.** A class that defines `__add__` without
  `__iadd__` is given one that calls `__add__`. It was made even when a base class had an
  `__iadd__`, so `b += 3` made a new object where CPython changes `b`. Now an inherited one
  wins, as CPython looks through every base before it falls back. All twelve in-place
  operators were affected (`synthesize_default_iop`).
- **`+a` on an `int` or `float` variable was refused.** Its method used a primitive that has no
  implementation.

Not fixed: [259](../259-one-module-variable-for-two-loops.md).

## Verification

`tests/operator_on_*.py` and `tests/inplace_operator_*.py`, on both backends and under
`--strict`.
