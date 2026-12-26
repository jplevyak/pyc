# issues/255: bound methods with defaults and keywords.
class B:
    def g(self, x, y=2): return x + y
class C(B):
    def g(self, x, y=5): return x * y
for o in [B(), C()]:
    m = o.g
    print(m(1), m(3, 4), m(3, y=6))
class D:
    def __init__(self, v): self.v = v
    def get(self): return self.v
class E(D):
    def get(self): return self.v + "!"
for z in [D("a"), E("b")]:
    k = z.get
    n = None
    print(k(), k())
