class A:
    n = 1
    @classmethod
    def g(cls, x): return (cls.__name__, cls.n, x)
class B(A):
    n = 2
a = A(); print(a.g(1)); print(B().g(2))
m = B().g
print(m(3), m(4))
