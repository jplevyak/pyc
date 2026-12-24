# 240 — `d.keys()`, `d.values()` and `d.items()` are iterators, not views

**Status:** open. Found 2026-12-23 writing `pprint`. **The first three are silent.**

`dict.keys()` returns `__dict_iter__` (`__pyc__/07_dict.py`), a one-shot
iterator over the keys the dict had at the call. CPython returns a view.

| program, `d = {1: "a", 2: "b"}` | CPython | pyc |
| --- | --- | --- |
| `print(d.keys())` | `dict_keys([1, 2])` | `<instance>` |
| `k = d.keys()`, then `list(k)` twice | two elements each time | two, then none |
| `k = d.keys(); d[3] = "c"`, then `for x in k` | sees 3 | does not |
| `len(d.keys())` | 2 | compile error |
| `d.keys() & {1}`, `==`, and the other set operations | a set, a bool | compile error |

Walking a view once, where it is made, is what programs mostly do, and it is right.

**Fix.** A view class per kind holding the dict, as `collections.ChainMap`'s
`_ChainKeys` does (`pyc_lib/collections/__init__.py`), whose `__iter__` makes the
iterator there is now. The cost to watch is analysis: `for k in d.keys()` would go
through one more object in every program, and `__dict_iter__` needed
`__pyc_clone_constants__` to keep two dicts apart (ifa/045). Measure the corpus.

**Verify.** The table as a test, `test_pyc.py` on both backends, a corpus sweep.
