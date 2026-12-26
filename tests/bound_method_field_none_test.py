# issues/255: a field that is None or a bound method.
class A:
    def g(self): return 1
class B:
    def h(self): return 2
import sys
a = A()
x = a.g if len(sys.argv) > 9 else B().h if len(sys.argv) > 0 else None
print(x is None, x is not None)
d = {"p": a.g, "q": None}
print([d[k] is None for k in sorted(d)])
class W:
    def __init__(self): self.cb = None
    def on(self, cb): self.cb = cb
    def fire(self, n):
        if self.cb is not None:
            return self.cb(n)
        return "idle"
class P:
    def __init__(self, t): self.t = t
    def hit(self, n): return self.t * n
w = W()
print(w.fire(1))
w.on(P("ab").hit)
print(w.fire(2))
