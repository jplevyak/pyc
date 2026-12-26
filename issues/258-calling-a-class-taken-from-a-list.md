# 258 — calling a class taken from a list of classes

**Status:** open. Found 2026-12-25.

```python
class X:
    def __init__(self, v): self.v = v
class Y(X): pass
print([type(c(9)).__name__ for c in [X, Y]])    # CPython: ['X', 'Y']
```

The C backend refuses it: "the dispatch of '__new__' has no arm for receiver type(s) X, Y".
The LLVM backend compiles it, and the program dies with an illegal instruction.

A class value has no run-time tag that the dispatch can test.

**Proposed fix.** Refuse on LLVM as on C, first. Then dispatch on the class value itself:
each class is one constant, so an arm can compare the value with it.

**Verification.** The program above on both backends, with a class that defines `__new__`
([256](closed/256-a-user-defined-new-is-never-called.md)) as well.
