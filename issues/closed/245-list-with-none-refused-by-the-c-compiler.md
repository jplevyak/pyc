# 245 — a list holding None and numbers can produce C that does not compile

**Status:** fixed 2026-12-24, the day it was found (issues/241). Not new: `d32b2241`
does the same. The C compiler refused the program; **LLVM compiled it and could print
0 for None** (`[0, 4, 60, 2]` for `[None, 4, 60, 2]`).

```python
def put(xs, i, v):
    if i > 90:
        print("far")
    xs[i] = v
    if v == 99:
        put(xs, i - 1, v + 1)
a = [n * 3 for n in range(4)]
b = [None, len(a), None, 2]
put(a, 1, 50 + len(a))
put(b, 2, 60 + len(a))
put(a, 2, 99)
put(b, 1, 99)
print(a, b)
```

`assigning to '_CG_int64' from incompatible type 'std::nullptr_t'`: the literal `b` is
built as a list of int64, with None stored into it. This one
happens to print right on LLVM; without `put`'s last two calls it does not.

A second program, with another cause: one function reading `xs[1]` of four lists, of
int, float, None-or-int and None-or-float.

```python
def snd(xs):
    r = xs[1]
    if r == 99:
        print("never", len(xs))
    return r
def f(n):
    return n * 2 + 1
nums = [f(e) for e in range(3)]
opt = [None, f(3), f(4)]
fl = [None, 2.5, f(4) * 0.5]
fs = [f(e) * 0.5 for e in range(3)]
print(snd(nums), snd(opt), snd(fl), snd(fs))
```

`C-style cast from '_CG_void' to '_CG_float64' is not allowed`. LLVM is right.

## Causes

- **The element type of a list literal left out the literal's own positions.** Flow
  analysis keeps them out on purpose: an element nothing was written to or read from is
  how a literal is known to fit a record. Written at a run-time index, the list becomes
  an array, and its element was then the written type alone, int.
  `compute_member_types` (`ifa/analysis/clone.cc`) now adds the positions when the
  layout is not a record.
- **A widened position's type had no C name.** Clone widens every position of
  `[None, 7, 9]` to `{None, int}`. When no variable holds that union,
  `collect_types_and_globals` (`ifa/analysis/fa.cc`) did not collect it, and the
  struct's fields came out `_CG_void`. It followed an element's type (ifa/182), not a
  member's.
- **C read an element at the destination's type.** With the first cause fixed,
  `get([None, 5.5, None], 1)`, whose result the analysis proves a float, was read 8
  bytes to an element from a list of 16-byte ones and printed `0.0`. The read now takes
  the element's own type when that is `{None, S}` (`cg_list_nil_scalar_elem`,
  `ifa/codegen/cg.cc`). Found by random programs, which now show none wrong (500 in C,
  500 on LLVM).

Test: `tests/list_literal_none_stored.py`.
