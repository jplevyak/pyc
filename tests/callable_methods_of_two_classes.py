class B:
    def __init__(self): self.k = 3
    def g(self, x): return x + self.k
class C:
    def __init__(self): self.s = "z"; self.k = 9
    def h(self, x): return x + self.k
for f in [B().g, C().h]:
    print(f(1))
d = {"a": B().g, "b": C().h}
for k in sorted(d): print(k, d[k](5))
