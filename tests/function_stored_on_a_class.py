# issues/253: a function stored on a class is a method of its instances in
# CPython. pyc refuses it where an instance reads the name.
class B:
    def g(self, x):
        return -1


class W(B):
    def g(self, x):
        return -2


def h(self, x):
    return x + 70


W.g = h
for o in [W(), B()]:
    print(o.g(1))
