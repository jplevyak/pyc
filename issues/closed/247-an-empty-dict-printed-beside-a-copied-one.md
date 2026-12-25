# 247 — an empty dict printed beside `dict(xs)` does not compile

**Status:** fixed 2026-12-24. Found the same day working on issues/242. Not new: `89b84670` does the
same. No subclass is involved.

```python
print({})
print(dict({"b": 2}))
```

CPython prints `{}` and `{'b': 2}`; pyc reports `'x' has no type` and
`unresolved call '__iadd__'`. Either line alone compiles, and so does
`print(dict(), {1: 2})`. A dict that never receives an item has no key type, and
`dict.__repr__` over it adds the text of a key with no type.

## Cause and fix

The family of [ifa/072](../../ifa/issues/072-FA-empty-container-notype-current-mechanism-and-plan.md).
Beside a literal the two dicts share one contour, which has a key type. `dict(xs)`
fills its dict through another function, the two are separated, and the empty one's
loop body is checked over keys that have no type. It is dead, but the test
`while i < self._len` does not fold. `self._len != 0` does (ifa/175), and the
iterators of `dict` and `set` already tested it.

- The other loops of `dict` and `set`, and `list.sort`'s, test it too. That also fixes
  `sorted([])` alone, and `list(e)`, `e.copy()` and the views of an empty dict.
- `tuple([])` did not print either: the length of a tuple made from an iterable was
  always unknown. When no source yields an element it is 0 (`P_prim_len`,
  `ifa/analysis/fa_prims.cc`).

Not covered: an unwritten `[]` that SHARES a contour with a list of ints. That is a
missing separation, not a loop that fails to fold; it stays in ifa/072.

Test: `empty_containers_beside_filled`.
