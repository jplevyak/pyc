# issues/254: operators between objects of several classes, reflected and in place.
class A:
    def __init__(self, v): self.v = v
    def __add__(self, o): return A(self.v + o.v)
    def __radd__(self, o): return A(self.v + o)
    def __iadd__(self, o):
        self.v += o
        return self
    def __eq__(self, o): return self.v == o.v
    def __lt__(self, o): return self.v < o.v
    def __str__(self): return "A%d" % self.v
class B(A):
    def __add__(self, o): return B(self.v * o.v)
    def __eq__(self, o): return self.v == -o.v
    def __str__(self): return "B%d" % self.v
    def __bool__(self): return self.v > 3
class C:
    v = 7
    def __add__(self, o): return A(self.v)
    def __eq__(self, o): return False
    def __lt__(self, o): return True
    def __str__(self): return "C"
L = [A(3), B(4), B(2), C()]
for x in L:
    for y in L:
        print(x + y, x == y, x < y, end="; ")
    print()
for z in [A(1), B(5)]:
    z += 3
    print(z, 4 + z, z != z, bool(z), sorted([z, A(2), B(1)])[0])
