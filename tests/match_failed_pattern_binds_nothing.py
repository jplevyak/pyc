# issues/273
# a failed pattern binds nothing
def f(v):
    x = 0
    match v:
        case [x, 2]: return "two " + str(x)
        case _: return "other " + str(x)
print(f([5, 2]), f([5, 3]), f([7]))
def g(d):
    a = "none"
    match d:
        case {"k": a, "t": "yes"}: return "yes " + a
        case _: return "no " + a
print(g({"k": "v", "t": "yes"}), g({"k": "v", "t": "no"}))
class P:
    __match_args__ = ("x", "y")
    def __init__(self, x, y):
        self.x = x
        self.y = y
def h(p):
    q = -1
    match p:
        case P(q, 0): return q
        case P(x=1, y=q) if q > 5: return q * 10
        case _: return q
print(h(P(3, 0)), h(P(1, 9)), h(P(1, 2)), h(P(4, 4)))
