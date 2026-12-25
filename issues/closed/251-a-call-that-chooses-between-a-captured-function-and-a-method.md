# 251 — a call that chooses between a captured function and a method is refused

**Status:** closed 2026-12-25. Found the same day with
[250](250-a-computed-class-attribute-does-not-override-a-method.md). It was refused, never a
wrong answer. The two forms still refused are [252](../252-a-class-attribute-whose-function-the-class-does-not-tell.md).

## Symptom

```python
def make(n):
    def m(self, x):
        return x + n
    return m

class Base:
    def g(self, x):
        return -1

class A(Base):
    g = make(len(sys.argv))

for o in [A(), Base()]:
    print(o.g(1))       # CPython: 2, -1.   pyc: mismatched field sizes
```

## Cause

The bound method's function field held a pointer for one class and the selector, which takes no
storage, for the other. The call has an arm per class, but the arm for `A` had no value to pass
as the function's captured variables: the call site has the selector there.

## Fix

- `determine_layouts` (`clone.cc`): in a closure's function field, a selector beside an
  instance that carries captured variables takes no storage.
- `cg_class_value_carrier_slot` (`codegen_common.cc`) names the field of the receiver that
  holds the instance. Both backends load it in that class's arm, and
  `cg_compute_slot_reads` counts the load, so the field is not elided.

## Verification

`tests/captured_function_or_method.py` on both backends.
