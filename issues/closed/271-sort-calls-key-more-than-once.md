# 271 — `sort` does not call `key` once per element

**Status:** closed 2026-12-26. Found 2026-12-26 with [269](269-builtin-classes-as-function-values.md).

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

## Fix

`list.sort` computes the keys first, once per element and in order, into a list that every move
keeps in step with the elements. If `key` raises, the list stays as it was. The elements still
move in place: no buffer of elements, which every element type would share. `min` and `max` with
several arguments call `key` once for each, in order.

Sorting 200,000 elements with a `key` takes 40 to 80% of the time it did; without one, the same.

## Verification

`tests/sort_key_*` match CPython on both backends, call by call.
