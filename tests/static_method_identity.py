class A:
    @staticmethod
    def g(x): return x
    @classmethod
    def h(cls): return cls
a = A()
print(a.g is A.g, a.g == A.g)
print(a.h() is A, a.h()().g(3))
print(hasattr(a, "g"), getattr(a, "g")(4))
