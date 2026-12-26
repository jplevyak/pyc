class A:
    @staticmethod
    def g(x, y=2): return x + y
class B:
    def g(self, x, y=5): return x * y
class C:
    @classmethod
    def g(cls, x, y=7): return x - y
for o in [A(), B(), C()]: print(o.g(1), o.g(1, 3), o.g(x=4))
