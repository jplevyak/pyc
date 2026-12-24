# 241 — a slice given to `__getitem__` has made-up bounds, and no `start`

**Status:** fixed 2026-12-24. Found 2026-12-23 writing `pprint`.

For a class with its own `__getitem__(self, k)`, `a[1:]` passed a `slice` whose
missing bounds were filled in: 1, 2147483647, 1, where CPython has 1, None, None.
The class (`__pyc__/03_slice.py`) names its fields `lower`, `upper` and `step`.

- `print(k)` shows `<instance>`. **Silent.** Giving it a `__repr__` would print
  `slice(1, 2147483647, 1)`, so that waits for the bounds.
- `k.step` is 1 where CPython has None. **Silent.**
- `k.start`, `k.stop`, `slice(1, 2)` and `slice(None, 2, None)` are compile errors.

`isinstance(k, slice)` works.

## Fix

- **Both forms are sent.** A subscript slice calls `__pyc_getslice__(i, j, s, a, b, c)`
  (likewise set and del): `i, j, s` as before, with `INT_MIN`, `INT_MAX` and 1 for a
  missing bound, which the built-in sequences' C helpers take; `a, b, c` as written,
  None for a missing one. `__pyc_any_type__`'s versions build
  `slice(a, b, c)` for a class's own `__getitem__`, `__setitem__` or `__delitem__`; the
  built-in sequences ignore the last three.
- **`slice`** has `start`, `stop`, `step`, one to three arguments, `repr`, `==`, `hash`
  (CPython 3.12's) and `indices()`.
- **A slice object indexes a built-in sequence**: `xs[s]`, `xs[s] = ys`, `del xs[s]`. A
  class forwarding its key (`return Seq(self.xs[k])`) needs it.
  These are second versions of the built-in methods, with a key typed `slice`, picked by
  dispatch (`inject_slice_key_methods`, `python_ifa_main.cc`). A test at the top of the
  ordinary `__getitem__` was tried first: it folded away and still kept
  `list.__getitem__` from being inlined (`linalg`: no emitted copy to 53). They are
  generated only for a program that names `slice` or defines an indexing method.
- A bound may be a variable holding None: `xs[lo:hi]`.

## Three compiler bugs it uncovered

- **A field that is always None in one clone and an int in another was read through one
  layout.** Silent: `s = e[n:] if n > 5 else e[:n]` printed `slice(None, None, None)`.
  Codegen reads such a union by run-time tag when the clones disagree (ifa/206), but
  "disagree" compared width and float-ness, and None and an int are both 8 bytes. It
  now compares the kind of value (`cg_layout_kind_agrees`). 250 random programs with
  ordinary classes of this shape did not reach it, so it is rare; not specific to
  slices.
- **A function returning a literal past C's int, or None, did not compile.** The
  literal was written as a C `long`, which the `{None, int64}` type refuses.
- **One function read two lists whose elements differ in size.** Clone merged
  `list.__getitem__` for a list of int (8 bytes an element) and for `[None, 4]` (16, with
  a None flag), because `[None, 4][1]` is an int like the other's, and LLVM read the
  first with the second's stride: `[0, 0, 13, 0, 0]` for `[0, 0, 0, 4, 13]`. Clone now
  keeps apart two containers of one class whose element size, or a tuple's position
  offsets, differ, where a primitive reads or writes the container
  (`same_operand_layouts`, `ifa/analysis/clone.cc`). It takes a
  `__getitem__` that is not inlined, so the first version of this fix showed it and no
  program was found that shows it today.

Tests: `tests/slice_objects.py`, `tests/large_int_or_none.py`,
`tests/container_layouts_shared_method.py` (the third; it passes without the fix too).

`__slice_iter__`, unused, is gone: six `.py.check` files count one direct call fewer.

Not done: ordering slices (`slice(1) < slice(2)`), and a slice inside a tuple index
(`a[1:2, 3]`).
