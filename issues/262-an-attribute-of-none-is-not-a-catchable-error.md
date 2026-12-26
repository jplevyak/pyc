# 262 — reading an attribute of a variable that holds None stops the program

**Status:** open. Found 2026-12-26 while fixing
[261](closed/261-a-static-method-through-objects-of-several-classes.md).

## Symptom

```python
class A:
    def g(self, x): return x + 2
class B:
    def g(self, x): return x + 3
def pick(i):
    if i == 0: return A()
    if i == 1: return B()
    return None
for i in range(3):
    try: print(pick(i).g(i))
    except AttributeError: print("AE")
```

CPython prints `AE` for the third. pyc prints
`Unhandled exception: 'NoneType' object has no attribute 'g'` and exits, on both backends. The
message is right; the `except` is not reached.

## Verification

The program above matches CPython on both backends.
