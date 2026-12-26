class A:
    g = lambda self, x: x + 2
class B:
    def g(self, x, y=5): return x * y
class C:
    def g(self, x, y=7): return x - y
for o in [A(), B(), C()]: print(o.g(1))
