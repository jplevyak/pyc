class B:
    def __init__(self, k): self.k = k
    def g(self, x): return x + self.k
    def h(self, x): return x * self.k
def plain(x): return x + 100
def other(x): return x - 1
for f in [B(3).g, plain, B(4).h, other, B(5).g]:
    print(f(7))
