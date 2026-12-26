# 173 — silent wrong answers the strict-suite comparison found

**Status:** open on two items; item 1 was fixed 2026-12-25. Filed 2026-09-29 from
[171](closed/171-permissive-accommodations-must-be-flagged-and-non-strict.md)'s
verification: every `tests/*.py` compiled with `--strict`, run, and compared
with CPython. Its first item, `isinstance` on a `{list, str}` value folding
to False, was fixed 2026-10-15 by refusing what no run-time tag can decide
(`cg_isinstance_tag_targets`; `tests/isinstance_dynamic.py.check_fail`).
Each item below is wrong the same way in every mode, so none is an
accommodation: each needs a fix or a refusal.

## 1. A class attribute read through a subclass or an instance after the class is mutated (fixed 2026-12-25)

An instance copied its class's attributes when it was made, and a subclass when it was
defined, so a later `A.n = 4` or `C.k += 1` was not seen through either. A store through a
class value (`cls.n += 1` in a classmethod, `type(self).n = v`) was lost altogether.

**Fix.** For a name that some code stores on a class and reads in any way but through that
class, CPython's lookup is written out as accessors (`lower_class_attributes`,
`python_ifa_main.cc`): the instance's own value if it has been given one, then the class's
current value, then the base's. They are the property accessors of 171 #13, chosen by
dispatch on the receiver's class. A class value has its own, as metamethods, and `B.n` by
name calls a static one. The two designs filed here, a shared cell and a redirected read,
both needed a change of representation. This needs none, and a name without such a store
compiles as before.

The scan is by attribute name, but only to decide which names take accessors. What a read
means is decided by dispatch, so an unneeded accessor changes nothing.
It respects scopes: `block` has a parameter named as one of its classes, and
`internalnode.leaf = 1` there is an instance's store.

**Refused:** a store through a value the scan does not see to be a class
(`def set(c): c.n = 1`), which was lost before, and a class that may get its own value of a
name it inherits from several bases. A function stored on a class is still
[253](closed/253-assigning-a-function-over-a-method-is-ignored.md).

**Not covered:** `getattr(o, name)` with a name computed at run time reads the copy.

**Verification:** `tests/class_attr_mutation*.py` (no longer known issues) and
`tests/class_attribute_*.py`, on both backends.

## 2. A global read before its definition sees the later value

`tests/scope_global_before_define.py` (run under `--test-scoping`, so the
binary never runs):

```python
class a:
  global z
  print(z)          # CPython: NameError.   pyc: prints 1
z = 1
```

A read CPython rejects at run time must be refused or checked at run
time, as closed/103 does for an executed undefined name; it must not see
a value from the future. The flow-insensitive global slot is
[ifa/050](../ifa/issues/050-FA-general-constant-propagation-unreachable-code.md)'s
subject; a write-once global (its 1b) answers this case exactly.

## 3. Deep recursion overflows the C stack; `sys.setrecursionlimit` is ignored

`tests/list_index_type_mismatch_salvage.py` (corpus `loop`) segfaults in
every mode: 16,883 frames of DFS recursion, and `ulimit -s unlimited`
runs it to completion. The program calls `sys.setrecursionlimit(100000)`,
which `pyc_lib/sys.py` accepts and ignores. Fix: run the program on a
stack sized to the limit (the runtime's `main` starts the program on a
thread with a large stack), and turn an overflow into CPython's
`RecursionError` rather than a SIGSEGV.

## Noted, not actionable here

- `lambda_class_attr`: the default instance repr is `<object>` where
  CPython prints `<__main__.A object at 0x…>`. The address can never
  match; printing the class name is cheap and is all that can.
- `zip_builtin`, `tuple_list_mix`: `len(zip(...))` and `zip(...)[i]`
  compile where CPython raises. The eager lists are a documented
  representation by the author's decision (README accommodation table).
- `list_tuple_union_method`: a `{list, tuple}` receiver,
  [ifa/102](../ifa/issues/closed/102-codegen-detected-conditions-are-refusals-or-demands.md).

## Verification

Re-run the comparison (the script is in 171's verification record):
every item matches CPython or is refused with a named diagnostic.
