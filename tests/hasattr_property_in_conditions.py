class A:
    def __init__(self, k): self.k = k
    @property
    def x(self):
        if self.k == 0: raise AttributeError("zero")
        if self.k == 1: raise ValueError("one")
        return self.k
class B:
    def __init__(self): self.y = "b"
def pick(i): return A(i) if i < 3 else B()
def f(o): return hasattr(o, "x")
def g(o):
    if not hasattr(o, "x"): return "none"
    return "x" + str(o.x)
def h(o):
    if hasattr(o, "x") and o.x > 1: return o.x
    return -1
def d(o): return getattr(o, "x", 100)
def w(o):
    n = 0
    while hasattr(o, "x") and n < 2: n += 1
    return n
for fn in (f, g, h, d, w):
    pass
for i in range(4):
    o = pick(i)
    try: print(i, f(o))
    except ValueError as e: print("VE", e)
    try: print(i, g(o))
    except ValueError as e: print("VE", e)
    try: print(i, h(o), w(o))
    except ValueError as e: print("VE", e)
    try: print(i, d(o))
    except ValueError as e: print("VE", e)
print([hasattr(pick(i), "x") for i in (2, 3)], 1 if hasattr(pick(2), "x") else 2)
