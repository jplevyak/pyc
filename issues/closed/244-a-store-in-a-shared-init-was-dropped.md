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

**The first landed fix (c591258e) was wrong too.** It took "the layouts agree" to
mean the widths agree. A subclass can keep a field of its own, one it reads, at
the offset where the base keeps `n`: same width, different field. The store then
overwrote it (`tests/shared_init_keeps_subclass_field.py` printed `[3]` for `[1]`,
and one arrangement crashed). Into a class whose field is dead, a store must now
land on that same field, by member and not by size; otherwise it goes per class.
A class with no tag to test is refused. The LLVM setter also recorded a layout
obligation for a store it does not emit, and refused `shared_init_class_chain`.

**Origin.** Not in release 0.3.0. Bisected to b1bdbc8c (2026-12-09, the stage-0
hoist becoming the default, [225](225-a-visitor-over-a-heterogeneous-tree.md));
its parent 0486d155 is right. The hoist deliberately lets one `__init__` serve a
family of classes, and the setters still assumed one class's layout.

**Measured** on 60 random class families (3 to 5 classes, mixed field types and
constructor orders) against CPython, C backend:

| build | right | refused | silently wrong |
| --- | --- | --- | --- |
| 0.3.0 | 60 | 0 | 0 |
| b1bdbc8c | 6 | 39 | 15 |
| c591258e | 58 | 2 | 0 |
| now | 60 | 0 | 0 |

The final code is right on all 300 programs of the wider set, on C and on LLVM.

Reads are not affected: a read through a union keeps the field live in every member.

Test: `tests/shared_init_field_read_by_subclass_only.py`. Gates and sweep in
[207](../207-core-library-batch.md), batch 8.

Gates on the final code: `test_pyc.py` 779/779 on C and LLVM locally, 788/788 on
both with Python 3.12 and clang 20; unit, IR, V-language, grammar, explorer.
Corpus sweep `1352cfe7+619eda8a`: all 77 verdicts and warning counts unchanged.
