class A:
    @staticmethod
    def s(x): return ("A.s", x)
class B(A):
    @staticmethod
    def s(x): return ("B.s", x)
    @classmethod
    def k(cls, x): return super().s(x)
print(B.k(1))
