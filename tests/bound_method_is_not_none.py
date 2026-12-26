# issues/255: a bound method nothing calls is still not None.
import sys
class C:
    def g(self): return "C.g"
def f(): return 1
def pick(n):
    if n: return C().g
    return None
print(pick(1) is None, pick(0) is None)
x = f if len(sys.argv) > 0 else None
print(x is None, x is not None, bool(x))
class H:
    def __init__(self, cb=None): self.cb = cb
    def has(self): return self.cb is not None
print(H().has(), H(C().g).has(), H(f).has())
y = getattr(C(), "g", None)
print(y is None, "yes" if y else "no")
