# 244 — a store in an `__init__` shared by two classes was dropped

**Closed 2026-12-23. Silent wrong answer, on both backends.** Found when splitting
`pprint`'s tests: `PrettyPrinter` and a subclass of it in one program, and the
dict keys came out unsorted.

```python
class P:
    def __init__(self, width, flag):
        self.width = width
        self.flag = bool(flag)
class Up(P):
    def show(self): return "%d %s" % (self.width, self.flag)
```

With a `P` and an `Up` both made, and `flag` read only by `Up`, `Up(2, True).show()`
gave `2 False`. The object is zero-filled, so any unread-by-`P` field read 0,
`False` or None.

**Cause.** One compiled `__init__` serves both classes, so the store's receiver is
the union `{P, Up}`. Code generation picks one member to name the field through
(`resolve_union_receiver`, the first that has the field) and skips the store if
that member's field is dead. Dead is a fact about one class; the store serves all.

**Fix.** Both backends' setters now ask about every class the store serves
(`ifa/codegen/codegen_common.cc`):

- `resolve_union_store` picks a member whose field is live, if there is one, so
  the store is dropped only when no member's field is read.
- One store through that member is right only if the other classes keep the field
  in the same place. A class whose field is dead need not
  (`cg_plan_shared_layout` places live fields only): with the first half of the
  fix alone, `tests/logging_caller_location.py` was refused by the layout
  contract, where a `Handler` subclass and `StreamHandler` differ. There
  `cg_union_store_arms` stores per class, chosen by the object's tag, and skips
  the classes whose field is dead. Reads already did this (ifa/206).

Reads are not affected: a read through a union keeps the field live in every member.

Test: `tests/shared_init_field_read_by_subclass_only.py`. Gates and sweep in
[207](../207-core-library-batch.md), batch 8.
