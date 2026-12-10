# issues/048: {None, S} for a numeric S is S and a None flag, so None and
# 0 / 0.0 / False stay distinct: returns, fields, globals, list and dict
# elements, tuple fields, is / isinstance / truthiness, and dispatch on a
# receiver that may be None (print, str, ==).
import sys
from typing import Optional


def find(xs: list[int], k: int) -> Optional[int]:
    for i in range(len(xs)):
        if xs[i] == k:
            return i
    return None


class Err:
    def __init__(self, msg: str, lineno: Optional[int] = None):
        self.msg = msg
        self.lineno = lineno

    def __str__(self) -> str:
        if self.lineno is None:
            return self.msg
        return self.msg + " at line " + str(self.lineno)


def ratio(a: int, b: int) -> Optional[float]:
    if b == 0:
        return None
    return a / b


def flag(n: int) -> Optional[bool]:
    if n < 0:
        return None
    return n > 0


def show(r):
    if r is None:
        print("none")
    else:
        print(r + 1)


def lowest(xs):
    best = None
    for x in xs:
        if best is None or x < best:
            best = x
    return best


# A zero is not None: a bare int slot could not tell them apart.
y = 0 if len(sys.argv) < 5 else None
print(y is None, y is not None)
show(find([3, 4], 3))
show(find([3, 4], 9))
errs = [Err("a", 0), Err("b"), Err("c", 7)]
for e in errs:
    print(e, e.lineno, e.lineno is None, e.lineno == 0, str(e.lineno))
    if e.lineno is not None:
        print("line", e.lineno)
print([find([5, 6, 0], k) for k in [5, 0, 9]])
opts = [find([1, 2], 2), None, 0]
print(opts, opts[1] is None, opts[2] is None)
d = {"x": find([3], 3), "y": find([3], 4)}
print(d["x"], d["y"])
t = (1, find([1], 2), "s")
print(t[1], t[1] is None)
print(ratio(1, 2), ratio(1, 0), ratio(0, 5))
print(flag(1), flag(0), flag(-1))
g = find([0], 0)
if g:
    print("truthy")
else:
    print("falsy", g)
v = find([1, 2, 3], 3)
print(isinstance(v, int), isinstance(find([], 1), int))
print(v == 2, v != 2, find([], 1) == None)
print("lowest", lowest([4, 0, 9]), lowest([]))


# `is not None` narrows (it lowers to `not isinstance(x, NoneType)`, whose
# `not` FA used to see through only in its bound-method form): the result
# is an int, so sorting it compares ints.
def or_minus_one(v):
    if v is not None:
        return v
    return -1


def key(x):
    v = x[2]
    return (x[1], v if v is not None else -1)


print(sorted([or_minus_one(find([1, 2], 2)), or_minus_one(find([], 1)), 0]))


# A tuple with a {None, int} position: every number-or-None position is laid
# out as {None, int}, so a run-time index reads at the right stride.
def mk(a, n):
    ln = None if n < 0 else n
    return (len(sys.argv), a, ln, "m")


ts = [mk("y", -1), mk("x", 4), mk("z", 0)]
for tt in ts:
    k, f, ln, m = tt
    print(tt[1], tt[2], tt[2] is None, k, f, ln, m)
print(sorted(ts, key=key))
ln = None if len(sys.argv) > 5 else 7
t3 = (5, ln, 9)
i = len(sys.argv)
print(t3[i], t3[i + 1], t3[i - 1], [v for v in t3])
