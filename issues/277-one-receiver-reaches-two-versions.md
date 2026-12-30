# 277 — one receiver object reaches two versions of a method, and no one argument chooses

**Status:** open. Found 2026-12-29 by random programs written to test
[276](closed/276-recursive-copy-of-nodes-with-mixed-constants.md). `--strict` refuses; the default mode warns, calls the
version in the object's method slot, and can then print the wrong answer or crash.

## Symptom

```python
import copy


class Node:
    pass


class C(Node):
    def __init__(self, value):
        self.value = value


class N(Node):
    def __init__(self, id):
        self.id = id


class B(Node):
    def __init__(self, left, right):
        self.left = left
        self.right = right


t = B(B(C(7), C("q")), C("p"))
c = copy.deepcopy(t)
e = copy.deepcopy(c.right)
if isinstance(e, C):
    print(e.value)
f = copy.deepcopy(c.left)
if isinstance(f, B):
    g = copy.deepcopy(f.left)
    if isinstance(g, C):
        print(g.value)
```

`codegen: cannot resolve the call to '__pyc_deepcopy__' (candidates: C.__pyc_deepcopy__, C.__pyc_deepcopy__): one
receiver object reaches two clones that are not interchangeable, chosen by an argument that neither its class tag
nor its method slot carries (ifa/121)`

## What is measured

24 random programs, each a function or method that reads two arguments holding nodes and copies of nodes, on both
backends with 276's fix. `--strict`: 14 are refused. Default mode: 9 of the 24 warn and then misbehave (wrong output
in 3, a crash or a run-time trap in 6). None is wrong without the warning. Two shapes:

- `__pyc_deepcopy__`, as above: one CreationSet of `C` is copied from two calls that need different versions.
- a method `pair(self, a, b)` whose versions differ in both `a` and `b`. 276's chooser wants one argument that
  decides alone.

## Where to look

- For `pair`: a test on several arguments together. `ArityDispatchCase` already holds a list of tests.
- For the copy: why the analysis binds one CreationSet to two contours of a method that takes little besides the
  receiver. If nothing observes a difference, they should be one contour. The same method is where shedskin's
  constants merge ([226](226-a-constants-value-over-the-whole-ast-walk.md)).

## Part fixed 2026-12-30: when the object's type decides

In 8 small programs refused with this message (built with the analysis changes tried for 226), no object reached two
versions. Several concrete types of one class did, one version each, and they shared the class's run-time tag. Such a
call is now `ARM_BY_TYPE` (`cg_build_dispatch_arm_plans`): `cg_plan_concrete_tags` gives the family's types their own
tags, and the call gets one arm for each version. A family is split only where a call would otherwise be refused.

42 random programs that copy mixed trees, `--strict`, both backends: 18 matched CPython, 1 was wrong and 23 were
refused before this and the copied tags of 226; now 25 match, none is wrong and 17 are refused. The 300 random visitors
and the strict corpus are unchanged. Test: `copied_types_take_their_own_version`.

**Still open:** the program at the top, where one object does reach two versions, and `pair`.
