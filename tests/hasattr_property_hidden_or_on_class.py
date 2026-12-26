class P:
    @property
    def x(self): return 1
class Q(P):
    x = 5
class R(P):
    def x(self): return 6
class N: pass
print(hasattr(Q(), "x"), hasattr(R(), "x"), hasattr(P, "x"), hasattr(Q, "x"), hasattr(N, "x"), hasattr(N(), "x"))
c = P
print(hasattr(c, "x"))
print(hasattr(3, "x"), hasattr("s", "x"), hasattr(None, "x"), hasattr([1], "x"))
print(getattr(Q(), "x", 0), getattr(N(), "x", 0))
