# 260 — a variable that holds different methods, or a method and a function, is refused

**Status:** closed 2026-12-26. Split 2026-12-25 from
[255](255-a-bound-method-kept-in-a-variable-from-one-of-several-classes.md). Refused, not
a wrong answer.

## Symptom

```python
class B:
    def g(self, x): return x + 1
    def h(self, x): return x + 2
def plain(x): return x + 100

for f in [B().g, B().h]:   # refused
    print(f(1))
for k in [B().g, plain]:   # refused
    print(k(1))
```

A list or table of callbacks takes this shape.

## Proposed fix

The value is a closure or a function's address. The closure's first slot holds the method's
name as a symbol, whose number both backends can compare. So: compare the value with each plain
function, then the first slot with each name, and in that arm make the method send of
issues/255 on the closure's object. The LLVM backend has such a chain for closures of
functions, where the first slot is an address.

## Verification

Both loops match CPython on both backends.

## Fix (2026-12-26)

`split_callees` (`ifa/optimize/inline.cc`), after inlining, turns such a call into a chain of
tests, so both backends emit calls they already dispatch. It replaces issues/255's
`split_bound_method_calls`, which is the case of one arm:

```
if v is f:        r = f(args)          # a function is its address: compared first
elif v[0] is g:   r = v[1].g(args)     # a closure's first part is its method's name
else:             r = (what is left)(args)   # an instance with __call__
```

The kinds of value come from the CreationSets that reach the call, not from the closure's type:
one type can stand for closures of several names. `dead.cc` keeps the closure's first part live,
and the method slots of each name. A class in the same variable has no test and is still refused.

Four older faults were in the way:

- **A function's value had several addresses.** On LLVM a function that calls one version of `f`
  took that version's address as `f`'s value (`fun_clone_called_in`), so a list of functions
  built there matched no arm. Only the operands of a registered primitive (a C call) take it now.
- On C, `plain is fs[0]` compared a global with that global's own address: silently `False`.
- On C, reading a function out of a tuple or a fixed list was skipped, since a function type had
  no size. The variable stayed null.
- On LLVM, a closure's first part was never written: a symbol had no value there.

The first made any call through a list of plain functions trap when one of them was compiled in
two versions (`tests/function_value_versions.py`).

Tests: `callable_*`, `function_value_versions`, `function_value_identity`.
