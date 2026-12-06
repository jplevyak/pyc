# issues/220: a class value is one object, not "this class or a subclass".
# Over {B, D(B)}, type(o) and a variable holding a class must answer D for
# a D (they answered B: the union of the two class values was absorbed
# into the base's).
class B:
    def __init__(self):
        self.a = 1


class D(B):
    pass


def pick(n):
    return D() if n > 1 else B()


for n in [1, 2]:
    o = pick(n)
    print(type(o).__name__, type(o) is D, type(o) is B, isinstance(o, D))
    k = D if n > 1 else B
    print(k.__name__, k is D, k is B)
