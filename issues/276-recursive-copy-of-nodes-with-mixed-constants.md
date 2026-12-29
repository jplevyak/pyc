# 276 — a recursive copy of nodes whose field holds several types is refused

**Status:** open. Found 2026-12-29 while looking for a small case of
[226](226-a-constants-value-over-the-whole-ast-walk.md)'s `deepcopy` errors. A refusal, not a wrong
answer, on both `--strict` and the default mode. Older than 226's field-load fix: `5afb1aa6` does the same.

## Symptom

```python
import copy

class Node: pass
class Const(Node):
    def __init__(self, value): self.value = value
class Bin(Node):
    def __init__(self, left, right): self.left = left; self.right = right

def show(n):
    if isinstance(n, Const):
        v = n.value
        if isinstance(v, str): return "s" + v
        if isinstance(v, int): return "i" + str(v + 1)
        return "?"
    if isinstance(n, Bin): return show(n.left) + "+" + show(n.right)
    return ""

t = Bin(Const(1), Const("a"))
print(show(t))
print(show(copy.deepcopy(t)))
```

`codegen: the value 'show' does not decide which of its two versions this calls (issues/270)`, at the
recursive call.

## What is measured

- `deepcopy` is not needed: a hand-written recursive `dup` is refused the same way.
- It needs the copy, two types in `value`, and the recursive reader. Each of these compiles and matches
  CPython: no copy (also with constants nested both ways, or in one list); one type of constant; no
  recursion, `show(c.left)` and `show(c.right)` from the module.
- The analysis reports no error. `IFA_DBG_FUNES=show`: six contours of `show`, two for `Bin` (original and
  copy) and four for three CreationSets of `Const`. One recursive call passes `{Const#2059, Const#2079}`
  and has an edge to a contour for each.

Not yet known: which of the two is at fault, the analysis for keeping two contours one call cannot tell
apart, or codegen for having no test that separates them.
