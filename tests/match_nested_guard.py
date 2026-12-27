# issues/273
class Pt:
    __match_args__ = ("x", "y")
    def __init__(self, x, y):
        self.x = x
        self.y = y
class Line:
    def __init__(self, a, b):
        self.a = a
        self.b = b
def seen(a, b):
    print("  guard", a, b)
    return a != 7
def f(l):
    match l:
        case Line(a=Pt(0, y), b=Pt(0, z)) if seen(y, z): return "vertical " + str(z - y)
        case Line(a=Pt(x, 0), b=Pt(z, 0)) if seen(x, z): return "horizontal " + str(z - x)
        case Line(a=Pt(x=p), b=q): return "other " + str(p) + " " + str(q.y)
for l in (Line(Pt(0, 1), Pt(0, 5)), Line(Pt(0, 7), Pt(0, 5)), Line(Pt(1, 0), Pt(4, 0)), Line(Pt(0, 0), Pt(3, 0))): print(f(l))
def g(v):
    match v:
        case [[a, 1], [b, c]] if a < c: return a + b + c
        case [[a, *r], _] if len(r) == 1: return a * 100 + r[0]
        case [x]: return len(x)
        case _: return -1
print(g([[1, 1], [2, 3]]), g([[5, 1], [2, 3]]), g([[5, 1, 2], [2, 3]]), g([[4, 5, 6]]))
# module level, a name kept across failed patterns
n = 100
for v in [1, 2, 3, 40]:
    match v:
        case 1: r = "one"
        case n if n % 2 == 0: r = "even " + str(n)
        case 3 | 5: r = "3 or 5, n is " + str(n)
    print(r, n)
