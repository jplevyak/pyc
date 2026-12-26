# issues/254: an expression tree whose classes share no base for the operator.
class T:
    def __init__(self, n, l=None, r=None):
        self.n = n; self.l = l; self.r = r
class Num:
    def __init__(self, k): self.k = k
    def __add__(self, o): return Add(self, o)
    def __mul__(self, o): return Mul(self, o)
    def ev(self): return self.k
class Bin:
    def __init__(self, a, b): self.a = a; self.b = b
    def __add__(self, o): return Add(self, o)
    def __mul__(self, o): return Mul(self, o)
class Add(Bin):
    def ev(self): return self.a.ev() + self.b.ev()
class Mul(Bin):
    def __add__(self, o): return Add(o, self)
    def ev(self): return self.a.ev() * self.b.ev()
e = Num(2) + Num(3) * Num(4)
print(e.ev())
xs = [Num(1), Num(2) * Num(5), Num(3) + Num(4)]
for x in xs:
    print((x + Num(1)).ev(), (x * Num(2)).ev())
opt = None
for x in [None, xs[0], xs[1]]:
    if x is not None:
        print((x + Num(9)).ev())
