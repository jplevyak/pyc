class Add:
    def __init__(self, n): self.n = n
    def __call__(self, x): return x + self.n
class B:
    def __init__(self, n): self.n = n
    def g(self, x): return x * self.n
    def h(self, x): return x - self.n
def plain(x): return x + 100
for f in [Add(3), B(4).g, plain, B(5).h, Add(6)]:
    print(f(10))
