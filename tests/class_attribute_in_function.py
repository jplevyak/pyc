def run():
    class L:
        n = 0
        def f(self):
            L.n += 1
            return self.n
    l = L()
    return l.f(), l.f()
print(run())
def two():
    class L:
        n = 0
    class M(L):
        pass
    m = M()
    L.n = 4
    return m.n, M.n
print(two())
