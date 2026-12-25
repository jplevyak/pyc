# 252 — a class attribute whose function the class does not tell is refused

**Status:** open. Split 2026-12-25 from
[251](closed/251-a-call-that-chooses-between-a-captured-function-and-a-method.md). Refused, not
a wrong answer.

## Symptom

- `g = one if c else two` in a class body, where `c` is known only at run time: the receiver's
  class does not decide which of the two functions `o.g(1)` calls.
- `__init__`, `__new__` or `__call__` as the result of a call. Each gets a wrapper that needs
  the parameters, and a call's result does not show them.

## Proposed fix

For the first, load the attribute from the receiver in that class's arm and compare it with
each function, as a call through a plain function value does. For the second, take the
parameters from the analysis rather than the syntax, or keep refusing.

## Verification

Both programs match CPython on both backends.
