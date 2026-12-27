# issues/273
class E(Exception): pass
class V:
    def __init__(self, n): self.n = n
    def __eq__(self, o):
        print("eq")
        if self.n == 3: raise E("eq")
        return self.n == o.n
class C:
    A = V(1)
    B = V(2)
def f(v):
    match v:
        case C.A: return "a"
        case C.B: return "b"
        case _: return "none"
for i in (1, 2, 3):
    try: print(f(V(i)))
    except E as e: print("caught", e)
def bad(x):
    print("bad", x)
    raise E("guard")
def g(v):
    match v:
        case 1 if bad(v): return "one"
        case [a, 2] if bad(a): return "two"
        case _: return "other"
for v in (0, 1):
    try: print(g(v))
    except E as e: print("caught", e)
for l in ([1, 1], [1, 2]):
    try: print(g(l))
    except E as e: print("caught", e)
class P:
    def __init__(self, x): self.x = x
    @property
    def y(self):
        print("y")
        return 2
def h(p):
    match p:
        case P(x=1, y=2): return "12"
        case P(x=1, y=3): return "13"
        case _: return "other"
print(h(P(1)), h(P(5)))
