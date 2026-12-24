# 240 — `d.keys()`, `d.values()` and `d.items()` are iterators, not views

**Closed 2026-12-24.** Found 2026-12-23 writing `pprint`. **The first three were silent.**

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

**Fix.** `__dict_keys__`, `__dict_values__` and `__dict_items__`
(`__pyc__/07_dict.py`) hold the dict and read its storage when asked. `for`, `list`
and the rest still walk the iterator there was. An OrderedDict's print as
`odict_keys(...)`. keys and items take `& | - ^` with any iterable, and comparisons
with a set or a view. As with `set`, comparing with anything else is a compile
error, where CPython's `==` gives False.

A view also carries its dict's lists in fields it never reads. dict and its
subclasses are one family, which the analysis keeps together
([225](225-a-visitor-over-a-heterogeneous-tree.md)), so a view of a `dict` and
one of a `defaultdict` shared a `_d` and their contents mixed. The lists' types are
what separates them.

Not provided: `.mapping`, and CPython's RuntimeError when a dict changes size while
it is walked. `items()` of two dicts with swapped key and value types, where one is a
subclass, was refused until later the same day
([ifa/231](../../ifa/issues/closed/231-FA-two-instances-with-swapped-list-types.md)).

**Verified.** `tests/dict_views.py`, `tests/dict_views_ordereddict.py`. Six tests
that print their call count went up by 3 each, for the three classes; the C
generated for one of them is unchanged but for id numbers.

**Cost.** Corpus sweep `cf07251b+1984748c` against `1352cfe7+619eda8a`: all 77
verdicts and warning counts the same, container CreationSets unchanged, and the
sweep took 444 s against 443 s. 60 of the 77 gain exactly 3 EntrySets and 76
CreationSets, the classes themselves; the most is msp_ss, 5 and 282. A loop over
`d.keys()` and `d.items()` runs as fast as before.
