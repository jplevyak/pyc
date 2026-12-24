# 242 — a subclass of `list`, `set` or `tuple`

**Status:** open. Found 2026-12-23 writing `pprint`. `dict` is done, and `int` and
`str` are [221](221-subclasses-of-int-str-and-dict.md).

| program | CPython | pyc |
| --- | --- | --- |
| `class L(list): pass`; `a = L(); a.append(1); print(a)` | `[1]` | **pyc segfaults** |
| `print(L())` | `[]` | `[<instance>]`, **silent** |
| `L([1, 2])` | a list | compile error |
| `class S(set): pass`, one element, printed | `S({1})` | `{1}`, **silent** |
| `class T(tuple): pass`; `T((1, 2))` | a tuple | compile error |

The segfault is in the analysis: `structural_assignment` calls `get_element_avar`
on the CreationSet of `L`, which has no element variable
(`ifa/analysis/fa.cc`, from `add_prim_send_constraints`).

**Fix.** An instance of a class deriving from `list` needs list's layout and
element, as `dict`'s subclasses keep dict's fields; `tuple`'s have a precedent in
`namedtuple` ([220](closed/220-a-tuple-that-carries-its-class.md)). Until then,
refuse the class statement: that ends the crash and both wrong answers.
