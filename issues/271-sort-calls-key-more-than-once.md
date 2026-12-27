# 271 — `sort` does not call `key` once per element

**Status:** open. Found 2026-12-26 with [269](closed/269-builtin-classes-as-function-values.md).

## Symptom

CPython calls `key` once for each element, in order, before it compares anything. pyc's
`list.sort` calls it at each comparison:

```python
def k(x):
    print("key", x)
    return x
print(sorted([5], key=k))        # CPython prints "key 5"; pyc never calls k
print(sorted([3, 1, 2], key=k))  # CPython: key 3, key 1, key 2; pyc: more calls, another order
```

So a `key` that prints, counts or raises behaves differently, silently, and a slow one is called
O(n log n) times or more.

## What to look out for

`list.sort` allocates no list on purpose (04_sequence.py): a buffer made there is one creation
point shared by every element type sort is called on. A list of keys is demanded per key type, so
measure what it does to the corpus's sorts.

## Verification

The program above matches CPython on both backends.
