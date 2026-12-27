class T:
    def __init__(self, s): self.s = s
    def name(self): return self.s
class Box:
    def __init__(self, a, b, c):
        self.a = a
        self.b = b
        self.c = c
class W:
    def __init__(self, x): self.x = x
p = W(Box(T("a"), [1], {"k": 1}))
q = W(Box([2], {"k": 2}, T("b")))
r = W(Box({"k": 3}, T("c"), [3]))
print(p.x.a.name(), p.x.b[0], p.x.c["k"])
print(q.x.a[0], q.x.b["k"], q.x.c.name())
print(r.x.a["k"], r.x.b.name(), r.x.c[0])
