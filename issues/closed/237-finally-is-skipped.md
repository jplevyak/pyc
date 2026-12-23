# 237 — a `finally` suite was skipped by `return`, `break` and `continue`, or left half done

**Closed 2026-12-23. Silent wrong answers.**

```python
def f():
    try:
        return "r"
    finally:
        print("cleanup")      # never ran

def g(name):
    try:
        raise KeyError(name)
    finally:
        print("fin %s" % name)   # never ran
        print("last")
```

## Causes

- `return`, `break` and `continue` jumped straight to their target. `with`
  had cleanup code on those paths; `finally` had none.
- An exception passing through stayed in the pending slot while the suite ran.
  The check after the suite's first call that can raise found it, took it for
  that call's own, and left the suite.

## Fix

A `finally` suite is one piece of code reached in several ways, and one
variable, `how`, says which: `None`, the exception, or a value for `return`,
`break` or `continue`. The suite runs with nothing pending; after it, `how`
decides where to go (`emit_leave` and `emit_finally`, python_ifa_build_if1.cc).
`with` and `finally` are unwound together, the innermost first.

`how` is told apart by class, not by a number, so that the analysis sees which
ways happen. After `try: return f()` the code below the statement is dead; a
flag would have kept it live and added `None` to the function's result.

## Verification

`tests/finally_always_runs.py`, `finally_on_leaving_a_loop.py`,
`finally_that_can_raise.py`, on both backends; gates and sweep in
[207](../207-core-library-batch.md), batch 6.
