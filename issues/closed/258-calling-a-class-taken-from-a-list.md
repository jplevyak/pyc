# 258 — a class known only at run time

**Status:** closed 2026-12-25. Found the same day. Parts of it were **silent wrong answers**.

## Symptom

`c` below is one of several classes: `for c in [A, B]`, `table[name]`, `A if t else B`.

| | before |
|---|---|
| `c(9)` | refused on C; an illegal instruction at run time on LLVM |
| `c.n` | **the first class's value, whatever `c` was** |
| `isinstance(o, c)` | **False** |
| `c.static()` | an uninitialized value was called: abort |
| `c.make()`, a classmethod | worked only when one function served every class |

## Fix

A class value is the address of its class object, so each of these is a chain that compares
`c` with the classes the analysis found, in both backends.

- **Calls:** `poly_dispatch_add_class_arms` adds arms to the ones that already compared plain
  functions' addresses. A classmethod's `cls` is an ordinary parameter that every class at the
  call reaches, so its arms are the classes whose attribute is that function.
- **Reads:** `cg_class_read_arms`. Each arm reads that class's prototype. The slot elision plan
  counts them.
- **`isinstance`:** `cg_isinstance_class_arms`, one ordinary test per class.

`c.n += 1` through such a variable also stored on the base when `c` was a subclass: the scan of
[173](../173-silent-deviations-found-by-the-strict-suite-check.md) item 1 cannot see that `c` is
a class. Every subclass now has a setter of its own.

## Refused

- A builtin class in the list (`for c in [int, str]: c("3")`).
- `issubclass(x, c)`, as before ([234](234-issubclass-at-run-time.md)).
- An unbound method, `c.m(o)`.
- A value that may be a class or an instance, when an attribute is read through it.
- An attribute that is, say, a float in one class and a string in another.

## Verification

`tests/class_value_*.py` and `tests/class_attribute_through_a_loop.py`, on both backends and
under `--strict`.
