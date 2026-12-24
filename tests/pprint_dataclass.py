# pprint of dataclasses: the fields when the __repr__ is the generated one,
# the text of a __repr__ of its own otherwise (issues/207).
from dataclasses import dataclass, field
from pprint import pprint, pformat
@dataclass
class Point:
    x: int
    y: float
    label: str = "origin"
@dataclass
class Shape:
    name: str
    points: list
    meta: dict = field(default_factory=dict)
    hidden: int = field(default=0, repr=False)
@dataclass
class Own:
    a: int
    b: int
    def __repr__(self): return "Own<%d and %d, a long text of its own>" % (self.a, self.b)
@dataclass
class Child(Own):
    c: int
@dataclass
class Quiet(Point):
    z: int = 3
    def __repr__(self): return "quiet and long enough to be too long"
@dataclass
class Empty:
    pass
p = Point(1, 2.5)
pprint(p)
pprint(p, width=20)
s = Shape("triangle", [Point(i, i * 0.5, "p%d" % i) for i in range(3)], {"color": "red", "area": "large"})
pprint(s)
pprint(s, width=40)
pprint([p, p], width=30)
pprint(Own(1, 2), width=10)
pprint(Child(1, 2, 3), width=10)
pprint(Quiet(1, 2.0), width=10)
pprint(Empty(), width=2)
pprint((p, "x", 3), width=20)
