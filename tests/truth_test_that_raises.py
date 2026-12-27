# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
class V:
    def __init__(self, n): self.n = n
    def __bool__(self):
        print("bool", self.n)
        if self.n >= 2: raise E("b" + str(self.n))
        return True
    def __hash__(self):
        if self.n >= 2: raise E("h" + str(self.n))
        return 1
    def __iter__(self):
        if self.n >= 2: raise E("i" + str(self.n))
        return iter([1])
class L:
    def __len__(self): raise E("len")
def a(v):
    if v: return "yes"
    return "no"
def b(v): return "t" if v else "f"
def c(v): return not v
def d(v, w): return bool(v and w)
def e(v):
    while v: v = V(v.n + 1)
    return "end"
def f(v): return [x for x in [1, 2] if v]
def g(v): return len({v: 1})
def h(v): return len({v})
def i(v): return len({x for x in [v]})
def j(v):
    for x in v: print("x", x)
    return 1
def k(v): return [x for x in v]
def m(v):
    if L(): return 1
    return 2
def n(v): return len(L())
def tr(fn, v):
    try: print(fn(v))
    except E as x: print("caught", x)
for q in (1, 2):
    v = V(q)
    tr(a, v); tr(b, v); tr(c, v); tr(e, v); tr(f, v); tr(g, v); tr(h, v)
    tr(i, v); tr(j, v); tr(k, v); tr(m, v); tr(n, v)
    try: print(d(v, V(1)))
    except E as x: print("caught", x)
