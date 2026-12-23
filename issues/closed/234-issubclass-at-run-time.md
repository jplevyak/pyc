# 234 — `issubclass` of a class known only at run time did not compile

**Closed 2026-12-23. The C compiler's error, not pyc's.**

`issubclass(c, B)` compiled only when the analysis decided it. Otherwise the C
backend emitted a call of `_CG_prim_issubclass`, which does not exist. A tuple as
the second argument answered False.

## Fix

A class value is one object, so `cg_issubclass_plan` (codegen_common.cc) lists
the classes the first argument may be that are subclasses, and both backends
compare it with each. The analysis takes a tuple of classes, nested as CPython
allows, through the test `isinstance` uses (`class_operand_accepts`). Each call
site is its own send, so the class argument stays a constant.

Refused with a reason: a first argument that may be `None` or not a class
(CPython's TypeError), and a second that may be one of several classes.

## Verification

`tests/issubclass_at_run_time.py` on both backends; gates and sweep in
[207](../207-core-library-batch.md), batch 6.
