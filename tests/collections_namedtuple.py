# issues/220 step 4: collections.namedtuple with constant arguments.
import collections
from collections import namedtuple

Point = namedtuple("Point", "x y")
Color = namedtuple("Color", "r, g, b", defaults=(0, 255))
Rec = collections.namedtuple("Rec", ["name", "size"])
Odd = namedtuple("Odd", ("a", "def", "a", "_b"), rename=True)
Empty = namedtuple("Empty", "")
Mod = namedtuple("Mod", "u v", module="m")


class Vec(namedtuple("Vec", "dx dy")):
    __slots__ = ()

    def length2(self):
        return self.dx * self.dx + self.dy * self.dy

    def __add__(self, o):
        return Vec(self.dx + o.dx, self.dy + o.dy)


p = Point(1, 2)
print(p, p.x, p.y, p[0], len(p), p == (1, 2), hash(p) == hash((1, 2)), isinstance(p, tuple))
print(Point(y=5, x=4), Point._fields, p._fields, type(p).__name__)
print(Color(10), Color(1, 2, 3), Color(g=7, r=6), Color._fields)
r = Rec("f", 12)
print(r, r.name, r.size, "%s=%d" % r)
o = Odd(1, 2, 3, 4)
print(o, Odd._fields, o._1, o._2, o._3)
print(Empty(), len(Empty()), Mod(1, 2))
v = Vec(3, 4)
print(v, v.length2(), v + Vec(1, 1), isinstance(v, tuple), type(v).__name__, Vec._fields)
a, b = v
print(a, b, sorted([Point(3, 1), Point(1, 9)]), {Point(1, 2): "pt"}[(1, 2)])
