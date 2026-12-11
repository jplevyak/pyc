# 048 — genuine scalar unions: exact where possible, refused otherwise

**Status: closed 2026-12-10.** `{None, S}` for a numeric `S` is now
represented exactly. Rewritten 2026-11-03; history in git
(`git show 23cd789:issues/048-none-int-field-pair-runtime-abort.md`).

## Scope

Unions that are REAL in CPython (one slot genuinely holds both kinds over
its lifetime) and have no pointer-shaped representation. A union that pyc
invented is an inference bug and is filed under `ifa/`. A placeholder that
is always overwritten before any read is not genuine either:
[ifa/191](../../ifa/issues/191-FA-an-always-overwritten-initial-value-stays-in-the-field-type.md)
keeps it out of the type.

## The table

| union | fixture | state | exact? |
| --- | --- | --- | --- |
| `{None, T*}` | `tests/nil_union_prealloc.py`, `none_receiver_raises.py` | nullable pointer; a `None` that arrives raises CPython's `TypeError` | yes |
| `{None, S}`, numeric `S` (int, float, bool) | `tests/optional_scalar.py`, `field_none_read_before_overwrite.py`, `implicit_none_strict_refuses.py`, `bool_or_none_fallthrough.py`, `none_or_int_operator_raises.py` (`.known_issue`) | `S` and a None flag, in every mode including `--strict` | **yes** |
| `{int, float}` element | `tests/list_mul_heterogeneous_element.py` (`.known_issue`) | permissive widens and warns (`show_numeric_coercions`; `fruntime_errors`, ifa/145), printing `[1.5, 0.0, 0.0]` for CPython's `[1.5, 0, 0]`; `--strict` refuses | no |
| `{None, S1, S2}`, `{int, str}` branch merge | `tests/branch_merged_scalar_union.py` | refused in every mode | no |

## The exact `{None, S}` (2026-12-10)

The open item was a permissive sentinel: `INT64_MIN` for None in an int
slot, a NaN payload in a float slot. That is inexact whenever a program
stores the sentinel value, so it could only ever be an accommodation. A
flag beside the value is exact, costs a word, and needs no flag or warning.
That is what landed:

- **Representation.** `_CG_opt<S>` in C (`pyc_c_runtime.h`: `{S v;
  _CG_bool none;}`), with constructors from `S` and from `nullptr` and an
  explicit conversion to `S`. In LLVM it is the literal struct `{S, i8}`.
  `cg_repr` reports `CGRepr::NIL_SCALAR` with width `2 × S`, and
  `cg_nil_scalar(sym)` names `S`. Clone (`determine_layouts`, list and
  tuple elements), `ast.cc`'s `compute_type_size` and FA's
  `sizeof_element` size it from that.
- **None is `nullptr` in C**, not `NULL`. clang's `NULL` is a `long`,
  which would build some(0). `_CG_opt` deletes its `long` constructor, so
  a stray `NULL` is a compile error, not a wrong answer.
- **Not a demand.** FA's four `{None, numeric}` demand tests ask
  `ATypeRepr::nil_numeric_irrepresentable()`. The BOXING check exempts
  `nil_scalar()`.
- **Layout of positional containers.** A list literal mixing `S`, `None`
  and `{None, S}` positions lays every position out as `{None, S}`,
  because the list's methods index it at the element's stride. So does a
  tuple whose element is `{None, S}` and which has a `{None, S}` position
  (`(5, ln, 9)` read at a run-time index). A read at a stride over fields
  of differing width is refused (`cg_record_stride_read_refusal`): see
  ifa/217 for the union-of-tuples case.
- **Operations.**
  - `is` / `is not`, `isinstance` and truthiness test the flag.
  - `x is not None` narrows. It lowers to `not isinstance(x, NoneType)`
    as a selector-first `__not__` send, and `peel_wrapper_def` saw through
    only the bound-method form, so it never narrowed. A nullable pointer
    needs no narrowing to be represented, which is why this went unseen.
    Corpus-wide it removes about one EntrySet and one CreationSet per
    program.
  - Dispatch on a receiver that may be None takes the None arm on the
    flag and passes `S` to the scalar arm.
  - A call that needs `S` (`x + 5`) runs the None check first
    (`nil_receiver_rval` → `emit_none_check`) and raises CPython's
    `TypeError`. It is not yet catchable: ifa/165 residual 1, the same gap
    as for pointers.

## What it unblocked

- shedskin's `error.py`, whose `Optional[int]` line number made this
  urgent (issues/196), with two more steps the same day. Its `Error`
  tuples come from several contours of `error()`, so they are several
  tuple CreationSets, and
  [ifa/217](../../ifa/issues/closed/217-a-union-of-tuples-read-at-a-stride-with-an-optional-position.md)
  makes their union readable. The sort key
  `x[2] if x[2] is not None else -1` re-reads `x[2]`, and a repeated
  constant-key read of a tuple now takes the narrowing
  ([196](../196-compiling-shedskin-with-pyc.md)). The port's `-1` edit is
  gone.
- `{None, bool}` ([ifa/118](../../ifa/issues/closed/118-union-field-representation-and-polymorphic-field-offset.md),
  closed).
- Four refusal fixtures, which now print CPython's answer.
- The generator `send()` warning (issues/172) still fires: a `next()`
  resume's None reaching a number is an imprecision of the send channel,
  not of this representation. It now names the `send()` call.

## Not covered

A module-level `best is None or x < best` is still refused. ifa/177's load
reuse narrows neither the right operand of `or` nor a branch that stores,
so the global is read again as `{None, int}`. Inside a function it works.
That is a narrowing gap, not a representation gap: issues/226.
