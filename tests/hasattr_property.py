class A:
    def __init__(self): self._x = 1
    @property
    def x(self): return self._x
    def m(self): return 2
class B:
    def __init__(self): self.y = 1
class C(A): pass
def pick(i): return A() if i == 0 else B() if i == 1 else C()
print(hasattr(A(), "x"), hasattr(B(), "x"), hasattr(C(), "x"), hasattr(A(), "y"), hasattr(A(), "m"))
for i in range(3):
    o = pick(i)
    print(hasattr(o, "x"), getattr(o, "x", 50), hasattr(o, "y"), getattr(o, "y", 60))
    if hasattr(o, "x"): print("x is", o.x)
    else: print("none")
