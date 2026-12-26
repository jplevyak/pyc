class B:
    def __init__(self, k): self.k = k
    def g(self, x): return x + self.k
def plain(x): return x + 100
def use(fs, v):
    out = []
    for f in fs: out.append(f(v))
    return out
print(plain(1.5))
print(use([B(1).g, plain], 2))
print(use([B(1.5).g, plain], 2.5))
