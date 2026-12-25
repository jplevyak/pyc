# issues/249: a method's name used in its class body is the function, and an
# alias or a lambda in a class body is a method.
class Table:
    def __init__(self, v):
        self.v = v

    def f(self):
        return self.v

    def plus(self, n):
        return self.v + n

    def d1(self, x=f, y=plus):
        return x(self) + y(self, 1)

    table = {"f": f}


print(Table(5).d1(), Table(6).d1(), Table.table["f"](Table(7)))


class V:
    def __init__(self, v):
        self.v = v

    def __add__(self, o):
        return V(self.v + o)

    __radd__ = __add__

    def __str__(self):
        return "V" + str(self.v)

    __repr__ = __str__


print(V(1) + 2, 3 + V(4), repr(V(5)), [V(6)])


class P:
    def __init__(self, v):
        self.v = v

    def f(self):
        return self.v

    g = f


class Q(P):
    def f(self):
        return -self.v


print(P(1).g(), Q(2).g(), Q(2).f())


class Base1:
    def g(self, x):
        return "base"


class Over1(Base1):
    def f(self, x):
        return "alias"

    g = f


print(Over1().g(1))


class Lam:
    __repr__ = lambda self: "lam"


print(repr(Lam()))


class Base2:
    def g(self, x):
        return "base"


class Over2(Base2):
    g = lambda self, x: "lam"


print(Over2().g(1))


class Base3:
    def g(self, x):
        return "base"


def module_fn(self, x):
    return "module_fn"


class Over3(Base3):
    g = module_fn


print(Over3().g(1))


def noisy(v):
    print("default", v)
    return v


def out(self, x, acc=[]):
    acc.append(x)
    return len(acc)


class Many:
    def __init__(self, v):
        self.v = v

    def many(self, x, acc=[]):
        acc.append(x)
        return len(acc)

    also = many
    third = also

    def d(self, x=noisy(3)):
        return self.v + x

    e = d

    @staticmethod
    def st(x):
        return x * 2

    su = st

    @classmethod
    def make(cls, v):
        return cls(v)

    build = make

    def gen(self):
        yield self.v
        yield self.v + 1

    __iter__ = gen
    o = out

    def __eq__(self, other):
        return self.v == other.v

    same = __eq__


a = Many(5)
print(a.many(1), a.also(2), a.third(3))
print(a.d(), a.e(), a.e(10), a.su(4), Many.su(5), Many.build(9).v, list(a), list(a.gen()))
print(a.o(1), a.o(2), out(a, 3), a.same(Many(5)), a == Many(6))


class Dflt:
    def __init__(self, v):
        self.v = v

    def f(self, x=1):
        return self.v + x

    g = f

    def d(self, h=f):
        return h(self) + h(self, 5)

    def gen(self):
        yield self.v

    more = gen

    def both(self, k=gen):
        return list(k(self))


print(Dflt(10).g(), Dflt(20).g(3), Dflt(30).d(), list(Dflt(4).more()), Dflt(6).both())


class Special:
    def __init__(self, v):
        self.v = v

    def __enter__(self):
        return self

    def close(self, *a):
        print("closed", self.v)

    __exit__ = close

    def size(self):
        return self.v

    __len__ = size
    __hash__ = size
    __bool__ = lambda self: self.v > 2


with Special(3) as sp:
    print(len(sp), hash(sp), bool(sp), bool(Special(1)))
