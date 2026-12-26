# issues/254: an __iadd__ from a later base wins over an earlier base's __add__.
class K:
    def __add__(self, o): return 1
class M:
    def __init__(self): self.v = 0
    def __iadd__(self, o):
        self.v += o
        return self
class D(K, M): pass
d = D()
d += 5
print(d.v)
class E(M):
    def __add__(self, o): return 9
class F(E):
    def __add__(self, o): return 10
f = F()
f += 2
print(f.v, f + 1)
