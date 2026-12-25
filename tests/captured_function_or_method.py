# issues/251: one call, `o.g(x)`, whose receiver has either a computed function
# with captured variables or an ordinary method.
import sys
N = len(sys.argv)


def make(n):
    def m(self, x):
        return x + n
    return m


def two(a, b):
    def m(self, x):
        return a + b * x + self.k
    return m


def wrap(f, tag):
    def w(self, x):
        return tag + f(self, x)
    return w


class Base:
    def g(self, x):
        return -1

    def call_g(self):
        return self.g(100)


class A(Base):
    g = make(N + 9)


class Const(Base):
    g = make(10)


class Plain(Base):
    def g(self, x):
        return x * 1000


class K(Base):
    g = two(N, N + 1)

    def __init__(self, k):
        self.k = k


class S(A):
    def __init__(self, v):
        self.a = v
        self.z = str(v)


class T(A):
    def g(self, x):
        return 5 + super().g(x)


class Other:  # not in the hierarchy
    def __init__(self):
        self.p = 1.5
    g = make(N + 50)


for o in [A(), Const(), Base(), Plain(), K(1), S(3), T(), K(2)]:
    print(o.g(1), o.call_g())
for other in [Other(), Base()]:
    print(other.g(1))


def call(o):
    return o.g(1)


print(call(A()), call(Base()))


def pick(i):
    if i == 0:
        return A()
    if i == 1:
        return Base()
    return None


for i in range(3):
    maybe = pick(i)
    if maybe is not None:
        print(maybe.g(i))
print([e.g(i) for i, e in enumerate([A(), Base(), A()])])


class P:
    def h(self, x):
        return "P" + str(x)


class Q(P):
    def h(self, x):
        return "Q" + str(x) + self.name
    h = wrap(h, "<" * N)

    def __init__(self, name):
        self.name = name


class R(Q):
    def h(self, x):
        return "R" + super().h(x)


for s in [P(), Q("n"), R("r")]:
    print(s.h(1))
