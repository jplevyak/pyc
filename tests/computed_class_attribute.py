# issues/250: a class attribute that is a computed value (`g = deco(f)`)
# hides an inherited method, and a function there binds the receiver.
import sys


def same(f):
    return f


def wrap(f):
    def w(self, x):
        return "<" + f(self, x) + ">"
    return w


def add(n):
    def m(self, x):
        return x + n + self.k
    return m


def outer(self, x):
    return "outer" + str(x)


class Base:
    def g(self, x):
        return "base"

    def call_g(self):
        return self.g(0)


class Same(Base):
    def f(self, x):
        return "f" + str(x)
    g = same(f)


class SubSame(Same):
    def f(self, x):  # does not change g
        return "sub"


class Module(Base):
    g = same(outer)


class Over(Same):
    def g(self, x):
        return "over " + super().g(x)


class Wrapped(Base):
    def g(self, x):
        return "w" + super().g(x) + str(x)
    g = wrap(g)


class Wrapped2(Wrapped):
    def g(self, x):
        return "w2" + super().g(x)
    g = wrap(g)


print(Same().g(1), SubSame().g(2), Module().g(3), Over().g(4))
print(Same().call_g(), Module().call_g(), Base().call_g())
for o in [Same(), Base(), SubSame(), Over()]:
    print(o.g(5))
for m in [Module(), Base()]:
    print(m.g(6))
print(Wrapped().g(7), Wrapped2().g(8))
bound = Wrapped2().g
print(bound(9), bound(len(sys.argv)))
print(Same.g(Same(), 10), Wrapped.g(Wrapped(), 11))


class Num:
    m = add(len(sys.argv))

    def __init__(self, k):
        self.k = k


print(Num(10).m(1), Num(20).m(1))


class Slot(Base):  # the instance's own function does not bind
    g = None

    def __init__(self, f):
        self.g = f


print(Slot(lambda x: x * 2).g(21))


# Operators and special methods.
class Ops:
    def __add__(self, o):
        return "base+"

    def __iter__(self):
        return iter([0])

    def __eq__(self, o):
        return False


def pair(f):
    def w(self, o):
        return f(self, o)
    return w


def alone(f):
    def w(self):
        return f(self)
    return w


class MyOps(Ops):
    def plus(self, o):
        return "my+" + str(o)

    def items(self):
        return iter([1, 2])

    def equal(self, o):
        return True

    def text(self):
        return "MyOps"
    __add__ = pair(plus)
    __iter__ = alone(items)
    __eq__ = pair(equal)
    __str__ = alone(text)


print(MyOps() + 3, [x for x in MyOps()], MyOps() == 1, MyOps())


# A name that is a property in a base.
class Prop:
    def __init__(self):
        self._v = 1

    @property
    def p(self):
        return self._v

    @p.setter
    def p(self, v):
        self._v = v * 10


class Plain(Prop):
    p = 5


a = Plain()
print(a.p, Prop().p)
a.p = 7
print(a.p, Plain().p)
b = Prop()
b.p = 2
print(b.p)
