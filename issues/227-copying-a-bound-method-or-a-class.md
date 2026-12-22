# 227: `copy` of a bound method or a class does not compile

Found 2026-12-22 while fixing the copy of a plain function
([226](226-a-constants-value-over-the-whole-ast-walk.md)). Every shape here is
refused, none is wrong at run time.

## Symptom

```python
import copy
class A:
    def __init__(self, k): self.k = k
    def m(self, x): return x + self.k
a = A(3)
f = copy.deepcopy(a.m)   # also copy.copy(a.m)
a.k = 100
print(f(1))              # CPython: 4 for deepcopy, 101 for copy
```

The C compiler refuses it: `assigning to '_CG_ps…' from incompatible type
'_CG_void'`.

```python
k = copy.deepcopy(A)     # CPython: A itself
print(k(1).k)            # pyc: 'k' has no type
```

## Cause

- **Bound method.** `__pyc_any_type__`'s `__pyc_copy__` and `__deepcopy__` both
  use the `copy` primitive, which codegen makes identity for a non-record. The
  analysis makes a new closure CreationSet for the result, whose type does not
  match.
- **Class.** `obj.__deepcopy__()` on a class value finds the method the class's
  instances use, unbound. Not examined further.

## What not to do

Letting the closure's own CreationSet flow through the primitive, as 226 does
for a function, compiles both and prints 101 for `deepcopy`. CPython's
`_deepcopy_method` copies the receiver: 4. That identity is right for
`copy.copy` only, so the two need separate implementations for a closure.

## Verification

Both programs above, on both backends, against CPython.
