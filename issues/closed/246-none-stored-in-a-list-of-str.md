# 246 — storing None in a list literal of strings can produce C that does not compile

**Status:** fixed 2026-12-24. Found the same day by random programs (issues/245). Not new:
`d32b2241` does the same. The C compiler refuses the program; LLVM is right.

`assigning to '_CG_string' from incompatible type '_CG_nil_type'`, at a store
`((_CG_ps43217)t3)->e1 = t4;` where the list `x` is a literal laid out as a record,
field 1 is a string, and the value stored is None through a helper
`def put(xs, i, v): xs[i] = v`. 4 of 500 random programs do it.

## Fix

The store at a constant position of a record-shaped list (`P_prim_set_index_object`,
`ifa/codegen/cg.cc`) wrote the value with no cast; None is a `void *`, which C++ does not
convert to `char *` by itself. Not only strings: any field that is a pointer (a list, an
instance, a tuple). It now casts to the field's type, for None alone: another pointer
type there would be a defect, and C++ still refuses it.

900 random programs all compile and match CPython in C (4 of the first 500 were
refused before).

Test: `tests/list_literal_store_none.py`.
