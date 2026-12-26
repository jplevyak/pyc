class A:
    @staticmethod
    def g(x): return x * 2
    @classmethod
    def h(cls, x): return cls.g(x)
class B:
    @staticmethod
    def g(x): return x * 3
    @classmethod
    def h(cls, x): return cls.g(x) + 1
class Hold:
    def __init__(self, o): self.o = o; self.f = o.g; self.k = o.h
    def go(self, x): return (self.o.g(x), self.f(x), self.k(x), self.o.h(x))
hs = [Hold(A()), Hold(B())]
for h in hs: print(h.go(2))
print([list(map(h.o.g, [1, 2])) for h in hs])
d = {i: h.o.h for i, h in enumerate(hs)}
print(d[0](5), d[1](5))
