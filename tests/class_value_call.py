# issues/258: classes taken from a list: called, read, and their methods.
class A:
    n = 1
    def __init__(self, v, w=2):
        self.v = v + w
    @classmethod
    def make(cls, v):
        return cls(v, 5)
    @staticmethod
    def s():
        return "A.s"
    def show(self):
        return ("A", self.v)
class B(A):
    n = 2
    @staticmethod
    def s():
        return "B.s"
    def show(self):
        return ("B", self.v)
class C:
    n = "c"
    def __init__(self, v, w=3):
        self.t = v * w
    @classmethod
    def make(cls, v):
        return cls(v)
    @staticmethod
    def s():
        return "C.s"
    def show(self):
        return ("C", self.t)
cs = [A, B, C]
for c in cs:
    o = c(4)
    print(o.show(), c.make(1).show(), c.s(), c(1, w=1).show(), isinstance(o, c))
