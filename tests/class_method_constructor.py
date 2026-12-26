class Shape:
    count = 0
    @classmethod
    def new(cls, *a):
        cls.count += 1
        return cls(*a)
    @classmethod
    def total(cls): return cls.count
class Sq(Shape):
    count = 10
    def __init__(self, s): self.s = s
    def area(self): return self.s * self.s
class Ci(Shape):
    count = 20
    def __init__(self, r): self.r = r
    def area(self): return self.r * 3
for o in [Sq(2), Ci(3)]:
    p = o.new(5)
    print(p.area(), o.total())
print(Shape.total(), Sq.total(), Ci.total())
