class T:
    def __init__(self, s): self.s = s
    def name(self): return self.s
class Box:
    def __init__(self, a, b):
        self.a = a
        self.b = b
class W:
    def __init__(self, x): self.x = x
def wrap(b): return W(b)
def first(w): return w.x.a
us = [wrap(Box(T("a"), [1])), wrap(Box(T("c"), [5]))]
vs = [wrap(Box([2], T("b"))), wrap(Box([3], T("d")))]
for u in us: print(first(u).name(), u.x.b[0] + 1)
for v in vs: print(first(v)[0] + 1, v.x.b.name())
