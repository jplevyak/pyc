# issues/256: a factory, an unrelated class and None: __init__ runs only on an instance of the class.
class Shape:
    def __new__(cls, kind, size):
        if cls is Shape:
            if kind == "c":
                return super().__new__(Circle)
            return super().__new__(Square)
        return super().__new__(cls)
class Circle(Shape):
    def __init__(self, kind, size):
        self.r = size
    def area(self):
        return 3 * self.r * self.r
class Square(Shape):
    def __init__(self, kind, size):
        self.s = size
    def area(self):
        return self.s * self.s
for k in ["c", "s"]:
    print(Shape(k, 2).area())
print(Shape("c", 3).area(), Square("s", 4).area(), Circle(kind="c", size=1).area())
class Other:
    def __init__(self):
        self.k = 5
class F:
    def __new__(cls):
        return Other()
    def __init__(self):
        print("never")
print(F().k, type(F()).__name__)
class N:
    def __new__(cls, v):
        if v < 0:
            return None
        return super().__new__(cls)
    def __init__(self, v):
        self.v = v
print(N(-1), N(2).v)
