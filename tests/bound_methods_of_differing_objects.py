# Bound methods of objects of one class that hold different types, called at one
# place: each call uses its own object.
class A:
    def __init__(self, v):
        self.v = v
    def m(self):
        if isinstance(self.v, str):
            return "s" + self.v
        return "i" + str(self.v + 1)
for f in [A(1).m, A("x").m]:
    print(f())


def pick(c):
    a = A(1)
    b = A("x")
    f = a.m if c > 0 else b.m
    return f()


class H:
    def __init__(self, f):
        self.f = f

    def call(self):
        return self.f()


print(pick(1), pick(0))
print(H(A(1).m).call(), H(A("y").m).call())
