# 226 — a Constant's value read over the whole `ast.walk`

**Status:** open, filed 2026-12-09 from
[closed/225](closed/225-a-visitor-over-a-heterogeneous-tree.md), whose
"Same family" section first recorded it. It is for
[196](196-compiling-shedskin-with-pyc.md) Step 4, but it is not yet known
to block shedskin: measure a real shedskin pass first, and take this up if
that pass needs it.

## Symptom

A function that reads a Constant's `value`, applied to every node
`ast.walk` yields (`--strict`, both backends):

```python
import ast

def kind(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return "s"
        if isinstance(node.value, (int, float)):
            return "n"
    return ""

tree = ast.parse("x = 'a'\ny = 1.5\nz = f(2, 'b')\n")
for node in ast.walk(tree):
    k = kind(node)            # CPython, the non-empty ones: s n n s
```

```
field type mismatch reading a union receiver's 'value' field (ifa/206)
```

(Since e0741a04 the stall guard stops this run at pass 72, about 29 s.
Before that it ran to the 100-pass cap.)

Through a function whose formal holds ONLY Constants (`kind` in
`tests/ast_bridge.py`), [closed/224](closed/224-an-undecidable-isinstance-is-not-a-demand.md)'s
backtrack splits the formal per Constant CreationSet and it compiles. Over
the whole walk, the formal holds every node class as well.

## What is known (measured 2026-12-09)

- **The demand is real.** The `.value` read is on a union of Constant
  CreationSets whose `value` fields differ: `str` in one, `int64` in
  another. `receiver_reads_correlated_field` sees it from pass 13 and
  exempts `kind`'s `node` from the stage-0 hoist.
- **Stage 0 cannot act on it.** `kind(node)` has one call site, in a loop
  in `__main__`, so ONE edge brings all 121 types (every node class plus
  the Constant CreationSets). A confluence split needs edges that bring
  different types.
- **A by-class partition cannot act on it either.** Every Constant
  CreationSet is the same class, so `record_class_partition` gives them all
  one contour.
- **The analysis plateaus.** Violations sit at 3, 166 and 28 for 15-40
  passes each; stage 0 and route 4 make small splits that settle nothing.

## The likely fix

Generalize closed/224's backtrack from "the formal holds only Constants"
to a large mixed union. Partition the formal at binding by CreationSet,
within the class the demand names: each Constant CreationSet gets its own
contour, and the other node classes stay together, hoisted. The demand
(the irrepresentable read) decides WHETHER to split. The CreationSets
of the class it reads only decide WHICH parts. Splitting all 121 types
would be structural, not demand-driven.

## Not a bug: the inline read

```python
for node in ast.walk(tree):
    if isinstance(node, ast.Constant) and isinstance(node.value, str): ...
```

Here `node.value` really is `str`, `int`, `float`, ... in one variable over
the loop, and nothing can split a loop local in `__main__`. `--strict`
refuses it (`field 'value' has no single representation`). That refusal is
correct; a program that needs this form must go through a function.

## Verification

- The `kind`-over-`walk` program above compiles under `--strict` and
  prints CPython's answer on both backends.
- `tests/ast_bridge.py` and the `Counter` visitor in closed/225 unchanged;
  `make test`; a corpus `check` sweep with no verdict change.
