# 247 — an empty dict printed beside `dict(xs)` does not compile

**Status:** open. Found 2026-12-24 working on issues/242. Not new: `89b84670` does the
same. No subclass is involved.

```python
print({})
print(dict({"b": 2}))
```

CPython prints `{}` and `{'b': 2}`; pyc reports `'x' has no type` and
`unresolved call '__iadd__'`. Either line alone compiles, and so does
`print(dict(), {1: 2})`. A dict that never receives an item has no key type, and
`dict.__repr__` over it adds the text of a key with no type.

Not located: why the same empty dict types when the other one is a literal. Start
there. An empty subclass instance (`class E(dict): pass`, `print(E({"k": "v"}), E())`)
fails the same way.
