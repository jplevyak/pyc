class A:
    @classmethod
    def g(cls, x): return ("a", x)
class C:
    @classmethod
    def g(cls, x): return ("c", x)
for o in [A(), C()]: print(o.g(1))
