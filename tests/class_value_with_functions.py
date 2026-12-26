# issues/258: functions and classes in one list, and exception classes.
def f(x): return ("f", x)
def g(x): return ("g", x)
class X:
    def __init__(self, x): self.x = x
    def __repr__(self): return "X(%d)" % self.x
class Y:
    def __init__(self, x): self.y = x
    def __repr__(self): return "Y(%d)" % self.y
for h in [X, Y]:
    print(repr(h(1)))
for h in [f, g]:
    print(h(2))
for h in [f, X, Y]:
    print(repr(h(3)))
class E1(Exception): pass
class E2(Exception): pass
def go(c):
    try:
        raise c("m")
    except E1 as e:
        print("E1", e)
    except E2 as e:
        print("E2", e)
for c in [E1, E2, None]:
    if c is not None:
        go(c)
class N:
    def __init__(self): self.a = 1
class M:
    def __init__(self): self.a = 2
class H:
    cls = None
    def __init__(self, c): self.c = c
    def new(self): return self.c().a
print(H(N).new(), H(M).new(), [h.new() for h in [H(M), H(N)]])
