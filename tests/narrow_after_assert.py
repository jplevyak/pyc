# After `assert isinstance(x, A)` x is an A (issues/226): the failing side
# leaves, so it does not bring the other classes back.
class N: pass
class A(N):
    def __init__(self, v, a): self.value = v; self.attr = a
class C(N):
    def __init__(self, v): self.value = v
class M(N):
    def __init__(self, i): self.id = i
def setter(d):
    if isinstance(d, A) and d.attr == "b":
        return True
    return False
def look(dec):
    if setter(dec):
        assert isinstance(dec, A)
        v = dec.value
        if isinstance(v, M):
            return v.id
    return "-"
for n in [A(A(M("x"), "b"), "c"), C(1), M("y"), A(M("z"), "b"), A(C(2), "l")]:
    print(look(n))
