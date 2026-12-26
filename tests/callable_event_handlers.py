class Btn:
    def __init__(self): self.h = []
    def on(self, f): self.h.append(f)
    def fire(self, s):
        for f in self.h: f(s)
class A:
    def __init__(self, n): self.n = n
    def show(self, s): print(self.n, s)
    def loud(self, s): print(self.n, s.upper())
def plain(s): print("plain", s)
b = Btn(); a = A("a")
b.on(a.show); b.on(a.loud); b.on(plain); b.on(A("z").show)
b.fire("hi"); b.fire("yo")
