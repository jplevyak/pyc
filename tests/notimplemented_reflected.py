class A:
    def __add__(self, o):
        return NotImplemented
class B:
    def __radd__(self, o):
        return NotImplemented
class C:
    def __radd__(self, o):
        return "C.radd"
class D(A):
    pass
class I:
    def __init__(self, v):
        self.v = v
    def __iadd__(self, o):
        if isinstance(o, I):
            self.v += o.v
            return self
        return NotImplemented
    def __add__(self, o):
        return I(self.v * 100 + o)
def show(f):
    try:
        print(f())
    except TypeError as e:
        print("TypeError:", e)
show(lambda: A() + B())
show(lambda: A() + C())
show(lambda: D() + C())
show(lambda: A() + A())
show(lambda: D() + 1)
show(lambda: A() + [1])
i = I(1)
j = i
i += I(2)
print(i.v, i is j)
i += 5
print(i.v, i is j)
def aug(a, b):
    a += b
    return a
show(lambda: aug(A(), 3))
