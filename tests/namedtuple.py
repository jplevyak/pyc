# issues/220: typing.NamedTuple is a tuple that carries its class.
from typing import NamedTuple


class VarLookup(NamedTuple):  # shedskin python.py:560
    var: int
    is_global: bool


class Pair(NamedTuple):
    a: int
    b: int = 10


class Point(NamedTuple):
    """A point."""
    x: float
    y: float = 0.0
    label: str = "p"
    origin = "here"  # a class attribute, not a field

    def norm2(self):
        return self.x * self.x + self.y * self.y

    def moved(self, dx):
        return Point(self.x + dx, self.y, self.label)


class Point3(Point):
    def __repr__(self):
        return "Point3<%r>" % (self.x,)


def show(t):
    # a NamedTuple and a plain tuple reach one function from two call sites
    a, b = t[0], t[1]
    return "%s %s %d" % (a, b, len(t))


v = VarLookup(3, True)
w = VarLookup(var=4, is_global=False)
print(v, w, v.var, v.is_global, v[0], v[-1], len(v))
a, b = v
print(a, b, v == (3, True), v != w, hash(v) == hash((3, True)))
print(isinstance(v, tuple), isinstance(v, VarLookup), type(v) is VarLookup, type(v).__name__)
print(VarLookup._fields, v._fields, repr(w), str(w), "%s" % (v,))
d = {v: "found"}
print(d[(3, True)], (3, True) in d, VarLookup(3, True) in d)
print(sorted([VarLookup(5, False), VarLookup(1, True), VarLookup(3, False)]))
print(show(v), show((7, "x")))
print(max(VarLookup(1, True), VarLookup(2, False)), VarLookup(1, True) < VarLookup(2, False))

p = Point(1.5)
q = Point(2.0, 3.0, "q")
print(p, q, p.norm2(), q.norm2(), p.moved(1.0), p.label, Point.origin, p.origin)
print(Point._fields, p == (1.5, 0.0, "p"), p.count(0.0), q.index("q"))
r = Point3(4.0, 5.0)
print(r, str(r), type(r).__name__, r.norm2(), isinstance(r, Point), r.x, r[2])
x, y, lab = q
print(x, y, lab)

# Iteration and slicing of a heterogeneous tuple are refused, NamedTuple or
# not, so these are on a homogeneous one.
pr = Pair(1)
print(list(pr), [c * 2 for c in pr], pr[1:], sum(pr), pr[::-1], tuple(pr), Pair(b=2, a=3))
print(pr + (9,), pr + Pair(5, 6), type(pr + pr).__name__)
