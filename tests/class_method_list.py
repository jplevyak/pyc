class A:
    @classmethod
    def h(cls, x): return (cls.__name__, x)
a = A()
fs = [a.h, A.h]
print([f(2) for f in fs])
