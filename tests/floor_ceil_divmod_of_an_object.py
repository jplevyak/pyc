import math
class F:
    def __init__(self, n): self.n = n
    def __add__(self, o):
        if isinstance(o, F): return F(self.n + o.n)
        if isinstance(o, int): return F(self.n + o)
        if isinstance(o, float): return self.n + o
        return NotImplemented
    def __radd__(self, o):
        if isinstance(o, int): return F(self.n + o)
        return NotImplemented
    def __repr__(self): return "F(%d)" % self.n
    def __floor__(self): return self.n
    def __ceil__(self): return self.n + 1
    def __trunc__(self): return self.n
    def __int__(self): return self.n
    def __float__(self): return self.n * 1.0
    def __round__(self, nd=None):
        if nd is None: return self.n
        return F(nd)
    def __abs__(self): return F(abs(self.n))
    def __neg__(self): return F(-self.n)
    def __pos__(self): return self
    def __rpow__(self, b): return b ** self.n
    def __divmod__(self, o): return (self.n // 2, F(1))
    def __format__(self, s): return "fmt" + s
    def __hash__(self): return self.n
    def __eq__(self, o): return isinstance(o, F) and o.n == self.n
f = F(3)
print(math.floor(f), math.ceil(f), math.trunc(f))
print(divmod(f, 2), divmod(17, 5), divmod(-7.5, 2))
print(math.floor(9007199254740993), math.ceil(-2.5), math.floor(True))
