# 175 — a raise inside an operator or item-subscript method does not reach the handler

**Status:** open on operators and item subscripts; slice subscripts fixed
2026-10-09. Rewritten 2026-11-03; the slice fix and the measurements are
in git (`git show 23cd789:issues/175-an-exception-raised-in-an-operator-method-does-not-propagate.md`).

## Symptom

```python
import sys
d = len(sys.argv) - 1
try: print(7 // d)
except ZeroDivisionError: print("caught zdiv")    # CPython: caught.   pyc: SIGFPE

class V:
    def __add__(self, o): raise ValueError("no add")
try: print(V() + V())
except ValueError: print("caught add")           # CPython: caught.   pyc: pending past the expression
```

The same for a class whose `__getitem__` raises, inside
`except KeyError:`: the handler does not run, and the pending exception is
reported as unhandled at the next call's check, after the statement has
gone on with whatever the method returned.

**`d[k]` on a dict without the key is worse (found 2026-11-20, issues/202):
`dict.__getitem__` does not raise at all.** It ends with
`return self._vals[0]` (`__pyc__/07_dict.py`), so a missing key reads the
first value, or past the end of an empty dict, and the program goes on:

```python
d = {"a": 1}
print(d["b"])          # CPython: KeyError 'b'.   pyc: 1, exit status 0
```

Making it raise is a one-line change, but until this issue's step 2 the
raise does not reach an `except KeyError:` around the subscript, so the
common `try: v = d[k] except KeyError: ...` idiom would stop the program
instead of taking the handler. Which of the two wrong answers is less bad
is the decision; both are silent today. `b'%c' % 300` prints `b''` where CPython raises
`OverflowError`.

## Mechanism

The frontend emits a pending-exception check (`emit_exc_check`,
`python_ifa_build_if1.cc`) after a CALL, not after an operator or an item
subscript, which lower to a method send (`PY_binop`, `call_method` to
`__getitem__`) with nothing after it. Separately, integer `//` and `%` by
zero trap in C instead of raising `ZeroDivisionError`.

The slice fix shows the shape: a check after the send carrying the send's
AST (so `exc_check_fold` can find the callee), the function counted
`can_raise` so callers keep their check, and the `pyc_program_has_raise`
gate armed by the AST shape. **Applied to every item access it cost +72 %
compile time corpus-wide (hq2x 27 s to 125 s)**: FA analyses every
exceptional arm before the post-FA fold removes the check. Do not re-run
that measurement.

## Plan

1. **Operators.** Emit the check after an operator send and measure that
   the fold removes it for int and float arithmetic, whose callees cannot
   raise; the cost on nbody, mandelbrot and chaos must be zero. Make
   `int.__floordiv__` and `__mod__` raise `ZeroDivisionError`.
2. **Item subscripts need a check that FA does not pay for up front.**
   Either place the check only after FA resolves the callee to one that
   can raise (a post-FA insertion, the inverse of the fold), or give FA a
   check whose exceptional arm is not analysed until a resolved callee
   can raise. This is exception LIVENESS, which
   [ifa/165](../ifa/issues/165-none-reaching-an-operation-is-silently-accepted.md)
   residual 1 also needs. [172](172-stopiteration-value-reads-the-global-exception-slot.md)
   needs exception VALUE flow, a bigger change this does not give
   (corrected 2026-11-14).
3. **Then the two stores that wait on it:** `tuple.__setitem__` raising
   `TypeError` (today `t[i] = x` mutates; making it raise without an item
   store check killed everything after the store and the program printed
   nothing, so it was reverted), and the bounds check of
   [179](closed/179-sequence-index-out-of-range-does-not-raise.md).

## Status (2026-12-03): steps 1 and 2 landed; step 2's item subscripts next

**Step 1.** A check follows every operator send (binop, unary, augassign in
all four target shapes, single and chained compare). `int.__floordiv__` and
`__mod__` raise `ZeroDivisionError` with CPython's messages, float and int
divisors both (`tests/int_zero_division_raises.py`), and
`operator_raise_propagates.py` passes. `ast_reaches_raise` arms the program
gate from an operator whose method a builtin raises, and `compute_can_raise`
follows operator selectors (`op_edges`), so `def f(a, b): return a // b`
called in a `try` keeps the caller's check.

Found on the way: a computed default (`def f(x=g())`) was built inside the
new function's scope, so its check jumped to that function's return label
and crashed SSU (sudoku2). `build_default_exprs` builds defaults in the
enclosing scope, which is where CPython evaluates them
(`tests/default_arg_raises.py`). This was pre-existing for any raising
default.

**Step 2 -- exception liveness in FA.** Three parts:

- `provably_constant_isinstance` answers "no exception pending" for a
  check whose sends all resolve to contours that cannot raise, so the
  exceptional arm is not walked. A send not yet resolved counts as cannot
  raise *yet*: `analyze_edge` re-queues the check (`requeue_exc_check`)
  when it gains an edge to a raising contour, and a pass whose
  `EntrySet::can_raise` grew re-runs non-selectively (`raise_flipped`).
- `EntrySet::can_raise` is seeded from `es->raises` (the contour reached
  its raising exit this pass) instead of `Sym::direct_raise`. A generator
  or coroutine body keeps the syntactic seed, and a function that resumes
  one through the runtime (`IFACallbacks::resumes_generator`: a call of
  `_CG_generator_advance`) inherits a generator body's bit, since that
  call has no FA edge.
- The cost was not the arms but the re-walks. Every growth of an IF
  condition re-walked the whole contour, and every check is an IF. The
  walk now resumes where it was asked to: per pass, `EntrySet::walked`
  holds the walk, and a grown condition or a released gate resumes at that
  IF or send (`resume_walk`, `ifs_testing`). SSU no longer places a phy at
  a check for a variable dead on its exceptional arm; it did so for every
  live variable at every check, which doubled hq2x's nodes. A variable
  live on that arm keeps its phy, because the handler needs the rename.

Also: an LLVM global for a program variable is named `g.<name>`. With the
bare name, `from math import sqrt` took `@sqrt` and the libm extern became
`@sqrt.4`, which does not link (`math_module.py -b`).

**Measured.** `make test` is green (618 on both backends). Corpus sweep
`check__default__00ab22da+59c27c79` against `check__default__32acb9c9`:
every compile, warning, run and stdout verdict is unchanged; ES/CS counts
move by a few per program (cs/shapes 3072/881 vs 3080/881). Compile wall
time is 1224 s vs 1283 s (-4.6 %). hq2x went from 54 s to 24 s. Two
programs got slower: othello3 from 197 s to 227 s and ac_encode from 18 s
to 25 s. Run time is unchanged on nbody (13.3 s), mandelbrot (1.2 s) and
chaos (75 s; 184 checks vs 94, all of them folded or free).

**Item subscripts (2026-12-04).** A check follows every item
`__getitem__` and `__setitem__` send: a load, a store in a plain, named or
annotated assignment, and both halves of `a[i] op= v`. `dict.__getitem__`
raises `KeyError(repr(key))` on a missing key, as `pop` and `__delitem__`
already did; it returned `self._vals[0]` before, silently. A subscript is
an operator to `ast_reaches_raise` and `compute_can_raise`
(`pyc_operator_method_names` gives `__getitem__`, `__setitem__` and the
slice selectors), which replaces the slice-only `raisers` rule.
`tests/dict_missing_key_raises.py` covers a load, a function boundary, the
`try: d[w] += 1 except KeyError` idiom, an int key and an empty dict.

The +72 % above was the full re-walk. On this mechanism, hq2x compiles in
6.9 s (6.6 s without the checks), ac_encode in 6.7 s (6.4 s), and chaos,
nbody and mandelbrot are within 3 %. Corpus sweep
`check__default__723d448d+75451d94` against
`check__default__00ab22da+59c27c79`: every verdict is unchanged, compile
wall time is 1262 s vs 1224 s (+3.1 %), and othello3 went from 227 s to
253 s. `splitter_mark_type.py`'s census gained `niltest=1`: the subscript
arms the program gate, so `__pyc_unhandled_exception__` is live, as for
`nil_receiver_method_send` in step 1.

**Step 3 (2026-12-04).** `tuple.__setitem__` raises `TypeError` ("'tuple'
object does not support item assignment"); it stored, silently. The bounds
checks of [179](closed/179-sequence-index-out-of-range-does-not-raise.md) landed
for `tuple`, `str`, `bytes` and `bytearray`, and not for `list`, whose
check cost timsort 44 % at run time:
[218](218-list-index-bounds-check-without-the-cost.md). Three bugs the
checks exposed were fixed with them:

- FA did not normalize a negative constant index (`get_obj_index`), so
  `u[-1]` on `("a", 2.5, 3)` read every field and was refused as
  `{str, float, int}`, while codegen normalized it. Pre-existing.
- Stage 5 skipped a demand on an SSU rename of a formal as a non-formal
  rvalue (`ssu_rename_of_formal`). A branch in a builtin method renames
  its `self`, and `none_default_arg_splits_record.py` (ifa/178) stopped
  splitting.
- The LLVM backend read a renamed function-valued variable from its
  slot, which nothing stored, since a formal typed by a function is left
  out of the signature: `d = {"a": f}; d["a"](3)` trapped. A Var typed by
  one function is now its address before anything else.

Measured: `make test` green (621 on both backends). Corpus sweep
`check__default__11b8ce6b+58ecd7a9` against
`check__default__723d448d+75451d94`: every verdict unchanged, compile wall
1266 s vs 1262 s, run wall 1254 s vs 1251 s.

## Verification

`tests/operator_raise_propagates.py` (`.known_issue`) flips to PASS; a
fixture for the item-subscript `KeyError`; corpus: no stdout or run-status
change and no measurable run-time change on the arithmetic-heavy programs.
