# issues/256: a dataclass, a class in a function, a raise from __new__.
from dataclasses import dataclass
@dataclass
class P:
    x: int
    y: int = 3
    def __new__(cls, *a, **k):
        print("new")
        return object.__new__(cls)
print(P(1), P(1, y=2) == P(1, 2))
def f():
    class L:
        def __new__(cls, a):
            o = super().__new__(cls)
            o.a = a
            return o
        def __eq__(self, o):
            return self.a == o.a
    return L(3) == L(3), L("z").a
print(f())
class T:
    __slots__ = ("a",)
    def __new__(cls, a, b=[]):
        o = super().__new__(cls)
        o.a = (a, b)
        return o
    @classmethod
    def make(cls):
        return cls(5)
    def twin(self):
        return type(self)(self.a[0])
t = T.make()
print(t.a, t.twin().a, T("s", [1]).a)
class E(Exception):
    pass
def bad(n):
    if n: raise E("in new")
class U:
    def __new__(cls, n):
        bad(n)
        return super().__new__(cls)
try:
    U(0); print("ok"); U(1); print("no")
except E as e:
    print(e)
