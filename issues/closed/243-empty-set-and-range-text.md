# 243 — `print(set())` printed `{}`, and `print(range(3))` printed `<instance>`

**Closed 2026-12-23. Silent wrong answers**, found writing `pprint`
([207](../207-core-library-batch.md), batch 8).

- `set.__str__` had no empty case, so an empty set printed as an empty dict
  does. CPython prints `set()`; `frozenset` was right.
- `range` had no text of its own and took the default, `<instance>`. It now has
  CPython's `__repr__`, `range(0, 3)`, with the step when it is not 1.

Test: `tests/set_and_range_text.py`. Two more classes print `<instance>` for
reasons that go deeper: dict views ([240](../240-dict-views-are-one-shot-iterators.md))
and slices ([241](../241-slice-objects-carry-sentinel-bounds.md)).
