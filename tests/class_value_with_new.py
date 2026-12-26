# issues/258: classes with a __new__ in a list.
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
print([type(c(9)).__name__ for c in [X, Y]])
