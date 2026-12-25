# 253 — assigning a function over a method is ignored when the call may reach another class

**Status:** open. Found 2026-12-25. **A silent wrong answer**, also in the compiler before
[250](closed/250-a-computed-class-attribute-does-not-override-a-method.md).

## Symptom

```python
class B:
    def g(self, x):
        return -1

class W(B):
    def g(self, x):
        return -2

def h(self, x):
    return x + 70

W.g = h
for o in [W(), B()]:
    print(o.g(1))       # CPython: 71, -1.   pyc: -2, -1, with no warning
```

With `W.g` a computed attribute (`g = make(n)`) it prints `-1` for `W`. When every receiver is
a `W` and the attribute is computed, the program is refused.

## Cause

Not measured yet. An attribute that some code stores outside its class's methods is excluded
from `Sym::bound_value_attrs`, because a function stored on an INSTANCE does not bind. A store
on the class does. The call then finds no match for the stored function, and nothing reports
that because another receiver's match succeeds.

## Proposed fix

Tell a store on a class from a store on an instance by the receiver's type in the analysis,
and bind the first. Separately, a call that drops one receiver's function while matching
another's must be a violation, so what is not supported is refused.

## Verification

The program above matches CPython or is refused, on both backends.
