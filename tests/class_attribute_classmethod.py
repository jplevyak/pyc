# issues/173 item 1: a classmethod counter on a class and its subclass.
class W:
    n = 0
    @classmethod
    def inc(cls):
        cls.n += 1
class V(W):
    pass
w = W()
v = V()
W.inc()
print(w.n, v.n, W.n, V.n)
V.inc()
W.inc()
print(w.n, v.n, W.n, V.n)
