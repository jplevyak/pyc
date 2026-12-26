class A:
    def __init__(self): self._x = 1
    def m(self): return 2
class B:
    def __init__(self): self.y = 1
def pick(i): return A() if i == 0 else B()
for i in range(2):
    o = pick(i)
    print(hasattr(o, "m"))
    if hasattr(o, "m"): print(o.m())
