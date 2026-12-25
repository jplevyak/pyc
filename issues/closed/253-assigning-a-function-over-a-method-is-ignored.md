# 253 — assigning a function over a method is ignored

**Status:** closed 2026-12-25 by refusing it. Found the same day. It was a silent wrong
answer. Supporting it is part of [173](../173-silent-deviations-found-by-the-strict-suite-check.md)
item 1.

## Symptom

```python
class W:
    def g(self, x):
        return -2

def h(self, x):
    return x + 70

W.g = h
print(W().g(1))         # CPython: 71.   pyc: -2, with no warning
```

It was filed for a call that may also reach another class. The measurement showed that one
class is enough. A store through a class value (`def patch(c): c.g = h`) and one over a
computed attribute (`g = make(n)`) were ignored too.

## Cause

Issue 173's: an instance is a copy of its class's prototype, and a method call goes to the
method the class body defined. A later store on the class reaches neither.

## Fix

`pyc_report_method_stores` (`python_ifa_main.cc`) runs on the finished analysis. For each
store in the program whose receiver is a class, not an instance, and whose value may be a
function, it asks whether some instance reads that name and gets it from that class, in MRO
order. If so the store is refused. A function that is read back only through the class
(`Config.hook = f`, then `Config.hook(1)`) still works, and so does a store over a method that
every instance's own class hides.

## Verification

`tests/function_stored_on_a_class.py` (refused) and
`tests/function_stored_on_a_hidden_method.py`, on both backends.
