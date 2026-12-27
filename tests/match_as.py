# issues/274
class Pt:
    __match_args__ = ("x", "y")
    def __init__(self, x, y):
        self.x = x
        self.y = y
def h(cmd):
    match cmd.split():
        case ["go", ("n" | "s") as d]: return "go " + d
        case ["go", d]: return "no way " + d
        case ["get", *things] as whole if things: return str(len(whole)) + ",".join(things)
        case [("quit" | "exit") as w]: return "bye " + w
        case []: return "nothing"
        case _: return "what"
for c in ("go n", "go x", "get", "get a b", "exit", "", "sing"): print(h(c))
def p(q):
    match q:
        case Pt(x=0 as a, y=b) as r: return "0 " + str(a) + str(b) + str(r.y)
        case Pt(1 as a, b): return "1 " + str(a) + str(b)
        case Pt(x=v, y=0) | Pt(x=0, y=v) | Pt(x=9, y=v) if v > 3: return "axis " + str(v)
        case _: return "none"
for q in (Pt(0, 2), Pt(1, 3), Pt(5, 0), Pt(9, 4), Pt(9, 1)): print(p(q))
def s(l):
    match l:
        case [0, a] | [a, 0]: return a
        case [1, a, b] | [a, b, 1]: return a * 10 + b
        case 7, a, *_: return a
        case _: return -1
print(s([0, 5]), s([6, 0]), s([1, 2, 3]), s([4, 5, 1]), s([7, 8, 9, 9]), s([3]))
