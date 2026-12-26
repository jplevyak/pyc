# issues/256: C.__new__(C) and cls.__new__(cls) make an instance without __init__.
class A:
    def __init__(self, x):
        self.x = x
    @classmethod
    def raw(cls, y):
        o = cls.__new__(cls)
        o.x = y
        return o
a = A.raw(3)
b = A.__new__(A)
b.x = 4
c = object.__new__(A)
c.x = 5
print(a.x, b.x, c.x)
