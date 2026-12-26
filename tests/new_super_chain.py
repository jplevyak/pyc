# issues/256: super().__new__ reaches the base's own __new__.
class A:
    def __new__(cls, *args, **kw):
        print("A.new", cls.__name__, len(args))
        return super().__new__(cls)
    def __init__(self, a):
        self.a = a
class B(A):
    def __new__(cls, a):
        print("B.new")
        o = super().__new__(cls, a)
        o.tag = "t"
        return o
b = B(3)
print(b.a, b.tag, A(4).a)
class X:
    log = []
    def __new__(cls, v):
        X.log.append(("X", v))
        return object.__new__(cls)
    def __init__(self, v):
        self.v = v
class Y(X): pass
class Z(X):
    def __new__(cls, v):
        X.log.append(("Z", v))
        return super().__new__(cls, v + 1)
class W(Y, Z): pass
print(X(1).v, Y(2).v, Z(3).v, W(4).v)
print(X.log)
