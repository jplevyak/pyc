# issues/258: classes taken from a dict or a tuple, or chosen by a condition.
import sys
class Dog:
    def speak(self): return "woof"
class Cat:
    def speak(self): return "meow"
kinds = {"dog": Dog, "cat": Cat}
def build(name):
    return kinds[name]()
print(build("dog").speak(), build("cat").speak())
t = (Dog, Cat)
i = len(sys.argv) - 1
c = t[i] if i < 1 else Cat
print(c().speak())
k = Dog if i else Cat
print(k().speak(), k.__name__)
class Shape:
    sides = 0
    @classmethod
    def of(cls, *a):
        return cls(*a)
    def __init__(self, name="s"): self.name = name
    def area(self): return 0
class Sq(Shape):
    sides = 4
    def __init__(self, w): 
        super().__init__("sq")
        self.w = w
    def area(self): return self.w * self.w
class Tri(Shape):
    sides = 3
    def __init__(self, w):
        super().__init__("tri")
        self.w = w
    def area(self): return self.w * self.w // 2
total = 0
for cls in (Sq, Tri):
    for w in range(1, 4):
        s = cls(w)
        total += s.area() * cls.sides
        print(s.name, cls.sides, s.area(), isinstance(s, cls), isinstance(s, Shape))
print(total)
print([k.of(5).area() for k in (Sq, Tri)])
handlers = {"sq": Sq, "tri": Tri}
print(sum(handlers[n](2).area() for n in ["sq", "tri", "sq"]))
