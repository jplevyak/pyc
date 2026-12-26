# A static or class method called by class name follows the MRO on a diamond.
class X:
    @staticmethod
    def s():
        return "X"
    @classmethod
    def c(cls):
        return "Xc"
    def m(self):
        return "Xm"
class Y(X):
    pass
class Z(X):
    @staticmethod
    def s():
        return "Z"
    @classmethod
    def c(cls):
        return "Zc"
    def m(self):
        return "Zm"
class V(Y, Z):
    pass
print(V.s(), V.c(), V.m(V()), V().s(), V().m())
