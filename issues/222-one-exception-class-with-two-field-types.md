# 222 — one exception class raised with two field types: `CalledProcessError.cmd`

**Status:** open. Filed 2026-12-06, while landing `subprocess` for
[196](196-compiling-shedskin-with-pyc.md). A compile-time refusal, not a
wrong answer. **It blocks shedskin**: shedskin's source raises
`CalledProcessError` with both shapes.

## Symptom

`tests/subprocess_mixed_cmd.py` (`.known_issue`): one program calls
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

## Mechanism (measured 2026-12-06)

The CreationSets are already separated. The merge happens downstream of
them, in two places.

1. **The exception slot.** `except E as e` and the unhandled-exception
   printer read `__pyc_exc__`, one global that holds every raise in the
   program ([172](172-stopiteration-value-reads-the-global-exception-slot.md)).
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
   [ifa/190](../ifa/issues/closed/190-CODEGEN-run-time-dispatch-census.md)
   ("one class, two clones at one call site"). The difference is that
   190's four cases are chosen by an argument, and this one by the
   receiver's CreationSet.

Fixing 1 alone, with exception value flow along the call graph, does not
fix shedskin. Its raises are uncaught, so they still meet at the printer,
which is one site in CPython too. Fixing 2 alone makes the exception case
a 190 case 4 at the printer. Under `--strict` that is a refusal unless the
printer dispatches on the CreationSet.

## What a fix needs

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

`tests/subprocess_mixed_cmd.py` flips to PASS on both backends, and under
`--strict`.
