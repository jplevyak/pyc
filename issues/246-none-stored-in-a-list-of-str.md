# 246 — storing None in a list literal of strings can produce C that does not compile

**Status:** open. Found 2026-12-24 by random programs (issues/245). Not new:
`d32b2241` does the same. The C compiler refuses the program; LLVM is right.

`assigning to '_CG_string' from incompatible type '_CG_nil_type'`, at a store
`((_CG_ps43217)t3)->e1 = t4;` where the list `x` is a literal laid out as a record,
field 1 is a string, and the value stored is None through a helper
`def put(xs, i, v): xs[i] = v`. 4 of 500 random programs do it.

A None and a string are both pointers, so the store probably needs only a cast to the
field's type, as the literal's own construction has (`cg_needs_nil_union_cast`).
