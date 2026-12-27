class T:
    def __init__(self, s): self.s = s
    def name(self): return self.s
class Box:
    def __init__(self, a, b):
        self.a = a
        self.b = b
class W:
    def __init__(self, x): self.x = x
u = W(Box(T("a"), [1])); v = W(Box([2], T("b")))
print(u.x.a.name(), u.x.b[0] + 1, v.x.a[0] + 1, v.x.b.name())
