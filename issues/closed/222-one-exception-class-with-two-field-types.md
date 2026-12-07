# 222 — one exception class raised with two field types: `CalledProcessError.cmd`

**Status:** closed 2026-12-06, the day it was filed (while landing
`subprocess` for [196](../196-compiling-shedskin-with-pyc.md)). It was a
compile-time refusal, not a wrong answer, and it blocked shedskin, whose
source raises `CalledProcessError` with both shapes. The fix is a demand in
route 4 (below). The residual, a handler reading `e.output` after both
`run` and `check_output`, is
[172](../172-stopiteration-value-reads-the-global-exception-slot.md)'s
(`tests/subprocess_mixed_output.py`, `.known_issue`).

## Fix (landed 2026-12-06)

Mechanism 2 below was the whole defect for shedskin's shape, and the
splitting machinery already existed: route 4's `UNTAGGED_DISPATCH`
(`split_css_by_defs`, `fa.cc`) splits a method contour's formal per
receiver CreationSet (`split_edges`) when an untagged dispatch is
ambiguous. Its trigger only knew one case: two contours of ONE function
over ONE untagged sym (quameon's int-list and float-list). It now also
fires when two untagged receivers reach DIFFERENT functions and no header
test separates them. That is codegen's own rule (`cg.cc`'s `directs`:
at most one untagged candidate; `poly_dispatch_layout_plan` and the arity
plan separate a list from a tuple, and tuples of different arity,
including fixed from dynamic).

- **Receivers only.** The edge's argument at call position 2 (after the
  selector, or the bound value of a bound-method call, which is how
  `x.__str__()` reaches FA). Counting every argument fired on
  `"%s" % self.args`'s tuple operands and broke
  `tests/deepcopy_union_receiver_keeps_method_slots.py`.
- **The confluence is found, not assumed.** A CreationSet whose content
  holds two of the receivers is named, as for the one-sym case. Otherwise
  the receiver is walked back to the CreationSet members that supply it,
  and the formal split is the one, in the NEAREST contour on that walk,
  two or more of whose CreationSets are those members' contours.
  `repr(self.args)` meets in `repr`'s contour, but the formal to split is
  its caller's `self` (`CompletedProcess.__repr__`).
- **No callee-formal filter.** Intersecting the receivers with the
  callee's formal looked more precise and was wrong: a str constant is its
  own CreationSet, the formal of `str.__str__` holds plain `str`, and the
  ambiguity vanished.

Codegen already dispatches between clones of one class by class tag, so
nothing changed there: forcing the split with `__pyc_clone_constants__` on
the reproduction compiled and ran on both backends and under `--strict`
before any FA change. The uncaught case needs no exception value flow: the
unhandled-exception printer's `e.__str__()` becomes an ordinary dispatch
over two clones.

**Measured.** Corpus `check`, same binary, the new trigger switched off
and on by a temporary environment variable (since deleted):
`check__PYC_UNTAGGED2_0__0455b8b5+75f20baa` against
`check__PYC_UNTAGGED2_1__0455b8b5+75f20baa`. Every verdict, warning count,
CreationSet count and stdout comparison is identical on all 77 programs.
The only change is softrender's EntrySets, 919 to 920. `make test` passes
on both backends. `tests/subprocess_mixed_cmd.py`, which is shedskin's
shape including the uncaught raise, passes on both backends and under
`--strict`.

## Symptom

`tests/subprocess_mixed_cmd.py`: one program calls
`subprocess.run(["false"], check=True)` and
`subprocess.run("exit 7", shell=True, check=True)`. CPython stores `args`
as given in `CalledProcessError.cmd`, so `cmd` is a list in one raise and
a str in the other. pyc refuses:

```
pyc_lib/subprocess.py:42: codegen: cannot resolve the call to '__str__'
(candidates: str.__str__, list.__str__)
```

`e.output` has the same shape: it is `None` from `run`, bytes from
`check_output`, and str from `check_output(..., encoding=...)`. So any
program that reads `e.output` after both calls is refused too.

shedskin does exactly this. `makefile.py:465` and `cmake.py:117` pass a
str with `shell=True, check=True`; `__init__.py:293` and `cmake.py:353`
pass a list with `check=True`. None of these is caught, so all of them
reach the unhandled-exception printer, which calls `e.__str__()`.

A program that uses only lists, or only strs, compiles and matches CPython
on both backends and under `--strict` (`tests/subprocess_argv.py`,
`tests/subprocess_shell.py`).

## Mechanism (measured 2026-12-06, before the fix)

The CreationSets are already separated. The merge happens downstream of
them, in two places.

1. **The exception slot.** `except E as e` and the unhandled-exception
   printer read `__pyc_exc__`, one global that holds every raise in the
   program ([172](../172-stopiteration-value-reads-the-global-exception-slot.md)).
   Both `CalledProcessError` contours meet there. The program never puts
   them in one variable; pyc does.
2. **Even when the merge is real, the method contour is not split by
   receiver.** This reproduction has no exceptions:

   ```python
   import sys
   class E:
       def __init__(self, cmd):
           self.cmd = cmd
       def __str__(self):
           return "C " + str(self.cmd)
   x = E(["a"])
   if len(sys.argv) > 1:
       x = E("s")
   print(x)
   ```

   It is refused the same way. `IFA_DBG_DISPATCHORIGIN=3__str__` shows
   where the two classes meet. The read of `self.cmd` (AVar 7722, in
   `__str__`'s one EntrySet) has two predecessors, 7732 and 8324. Each
   is a CreationSet of `E` holding one class. So `E` was split by `cmd`'s
   type, but the one `__str__` contour receives both `E` contours as
   `self`. FA's own dispatch check reports nothing (`DISPATCHFAIL ...
   sites=0`), and its origin classifier calls the meeting point a local:
   `local=1 -> unseparable`. Codegen then finds `str(self.cmd)` has two
   candidates. Here `x` is a genuine branch merge, so this is case 4 of
   [ifa/190](../../ifa/issues/closed/190-CODEGEN-run-time-dispatch-census.md)
   ("one class, two clones at one call site"). The difference is that
   190's four cases are chosen by an argument, and this one by the
   receiver's CreationSet.

Fixing 1 alone, with exception value flow along the call graph, does not
fix shedskin. Its raises are uncaught, so they still meet at the printer,
which is one site in CPython too. Fixing 2 alone makes the exception case
a 190 case 4 at the printer. Under `--strict` that is a refusal unless the
printer dispatches on the CreationSet.

## What a fix needed (as filed)

- A demand that splits `__str__`'s contour by the receiver's CreationSet
  when the receiver holds several contours of one class: the call into
  `__str__` dispatched on `self`'s CreationSet, not just its class.
  shedskin's answer for the same shape is two template instances of the
  class. Whether pyc's class tag can tell two clones of one class apart
  at run time is the first thing to check.
- Then the exception slot (172), or a printer that dispatches on the
  CreationSet, so the uncaught case compiles under `--strict`.

Not a fix: making `cmd` always a list (or always a str) in
`pyc_lib/subprocess.py`. `e.cmd` is the caller's `args` in CPython, and
its `str()` differs (`'exit 7'` against `['exit 7']`).

## Verification

`tests/subprocess_mixed_cmd.py` passes on both backends and under
`--strict`.
