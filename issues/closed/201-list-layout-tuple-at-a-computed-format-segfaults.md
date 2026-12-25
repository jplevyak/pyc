# 201 — a list-layout tuple at a computed `%` segfaults

**Status:** fixed 2026-12-24. Filed 2026-11-19, found writing the test for
[199](199-percent-r-in-a-computed-format.md). Present before 199's
change (checked against the pushed HEAD `ce537989`). A crash at run time.

## Symptom

```python
def fmt(k):
    return "%s" if k == 0 else "[%s|%s]"
n = len("abcd")
xs = tuple(["u", "v"])
print(fmt(n - 3) % xs)     # CPython [u|v]   pyc: Segmentation fault
```

`tuple(list)` and a tuple slice have a run-time arity, so the tuple has
LIST layout (ifa/109): one element type, no fixed fields.

## Cause

`format_string_codegen` (`python_ifa_main.cc`) spreads a tuple operand into
the vararg list only when it is a fixed-arity record
(`is_tuple = Type_RECORD && !cg_has_classtag`). A list-layout tuple is not
one, so it is passed as a single pointer argument, and the format's
conversions then read past the varargs.

Its `__pyc_fmtconv__` (the run-time loop variant) already builds the
converted elements back into a list-layout tuple, so the values are right;
only the call is wrong.

## Fix (proposed)

A runtime entry that takes the sequence instead of varargs:
`_CG_format_string_seq(fmt, tag, seq)`, which reads `len(seq)` elements of
the one element type and formats them as `_CG_format_string_tagged` does,
raising CPython's "not enough / not all arguments converted" for a length
mismatch (as `tuple.__pyc_fmtargs__` does, issues/174). Both emitters need
it: `format_string_codegen` and the LLVM lowering in `cg_emit_llvm.cc`.

## Tests to add

Extend `tests/format_nonconstant_repr.py` with `tuple(list)` and a tuple
slice as the operand, of strs, ints and floats.

## Fixed

`str.__mod__` no longer passes a computed format's arguments to C as varargs. C helpers
(`_CG_fmt_spec`, `_CG_fmt_text`, `pyc_c_runtime.h`) hand out the format's pieces, each value
renders itself as text for the conversion it meets (`__pyc_fmtarg__`), and the texts are
joined. A list-layout tuple is a loop over its elements. `_CG_format_string_tagged` and its
type tags ([165](165-percent-d-truncates-a-64-bit-int-to-32-bits.md)) are gone from the
runtime and both backends. A computed format of three arguments takes 0.75 us, against
0.27 before; a constant one is unchanged.

A first version split the format into a list in Python. That made `--strict` refuse
sunfish, which formats nothing at run time: before the types converge, `op.slot % 2` in
`re` may be a str's, so the body is analysed, and its lists shared a contour with the
program's ([ifa/170](../../ifa/issues/170-FA-contours-minted-on-transient-types-are-never-remerged.md)).
A builtin operator's body should not create containers.

Also right now, for a computed format: too few or too many arguments, an unknown
conversion and an incomplete format raise CPython's errors, and `%(key)s` takes a dict
(of one value type).

Test: `format_computed_arguments`.
