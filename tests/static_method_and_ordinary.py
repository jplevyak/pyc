class Base:
    def run(self, x): return self.op(x)
    @staticmethod
    def op(x): return x
class P(Base):
    @staticmethod
    def op(x): return x + 1
class Q(Base):
    def __init__(self, k): self.k = k
    def op(self, x): return x + self.k
class R(Base):
    k = 9
    @classmethod
    def op(cls, x): return x * cls.k
for o in (Base(), P(), Q(5), R()): print(o.run(2), o.op(3))
