# issues/186: the last definition of a name in a class body wins, and a use
# between two definitions means the earlier one.
def loud(f):
    print("decorating")
    return f


class A:
    @staticmethod
    def f(x):
        return 1

    def f(self):
        return 2

    @property
    def p(self):
        return 1

    @p.setter
    def p(self, v):
        print("set", v)

    @property
    def p(self):
        return 5

    @loud
    def g(self):
        return "g1"

    @loud
    def g(self):
        return "g2"

    def d(self, x="s"):
        return 1

    def d(self, x=4):
        return x


print(A().f(), A().p, A().g(), A().d())
try:
    A().p = 3
except AttributeError:
    print("no setter")


class Base:
    def f(self, x):
        return x

    f1 = f

    def f(self):
        return "two"

    def __init__(self, a):
        self.a = a

    def __init__(self):
        self.b = "b"


class Derived(Base):
    def f(self):
        return "B"

    def f(self):
        return "B2" + super().f()


print(Base().f(), Base().f1(3), Base().b)
for o in (Base(), Derived()):
    print(o.f())


class MethodLast:
    f = 3

    def f(self):
        return 2


class ValueLast:
    def f(self):
        return 2

    f = 3


print(MethodLast().f(), ValueLast().f)


def one():
    print("default evaluated")
    return 1


class Defaults:
    def d(self, x=one()):
        return 1

    f = 3

    def e(self, x=f):
        return x

    f = 4

    def f(self):
        return self.e()


print(Defaults().d(), Defaults().f())


class It:
    def __init__(self):
        self.n = 0

    def __iter__(self):
        return self

    def __next__(self):
        return 100

    def __next__(self):
        self.n += 1
        if self.n > 3:
            raise StopIteration
        return self.n


class V:
    def __init__(self, v):
        self.v = v

    def __add__(self, o):
        return 0

    def __add__(self, o):
        return V(self.v + o.v)

    def __str__(self):
        return "first"

    __str__ = None

    def __str__(self):
        return "V" + str(self.v)


def make():
    class Local:
        def go(self, a, b):
            return a + b

        def go(self, a):
            return a

        def go(self):
            return "local"

    return Local()


print(list(It()), V(1) + V(2), make().go())
