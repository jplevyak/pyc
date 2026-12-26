# issues/258: attributes read through a class known only at run time.
class A:
    n = 1
    t = "a"
class B(A):
    n = 2
class C:
    n = 3
    t = "c"
for c in [A, B, C]:
    print(c.n, c.t, hasattr(c, "zz"), getattr(c, "n"))
class P:
    n = 1
    def __init__(self): self.v = "a"
class Q:
    n = 2
    def __init__(self): self.v = "b"
reg = {}
def register(z):
    reg[z.__name__] = z
    return z
register(P)
register(Q)
for k in sorted(reg):
    print(k, reg[k].n, reg[k]().v)
pick = [None, P, Q]
for z in pick:
    if z is None:
        print("none")
    else:
        print(z.n, z().v)
