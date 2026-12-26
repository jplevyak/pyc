class A:
    n = 1
    @classmethod
    def g(cls, x): return (cls.__name__, cls.n, x)
class B(A):
    n = 2
for o in [A(), B()]: print(o.g(1))
