# issues/255: bound methods passed to functions, kept in lists, and used as a sort key.
class B:
    def __init__(self): self.k = 10
    def g(self, x): return self.k + x
class A:
    def __init__(self): self.z = "s"; self.k = 20
    def g(self, x): return self.k * x
def ap(f, v): return f(v)
for o in [A(), B()]:
    print(ap(o.g, 3))
class Q:
    def __init__(self): self.k = 10
    def g(self, x): return self.k + x
class P(Q):
    def g(self, x): return self.k * x
fs = [z.g for z in [P(), Q(), P()]]
for f in fs: print(f(4))
print(sorted([3, 1, 2], key=Q().g), list(map(fs[0], [1, 2])))
