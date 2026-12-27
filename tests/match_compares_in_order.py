# issues/273
# comparisons stop at the first that decides
class E:
    def __init__(self, n): self.n = n
    def __eq__(self, o):
        print("eq", self.n, o.n)
        return self.n == o.n
class C:
    A = E(1)
    B = E(2)
def f(v):
    match v:
        case C.A | C.B: return "a or b"
        case _: return "none"
print(f(E(1)), f(E(2)), f(E(3)))
def g(v):
    match v:
        case [C.A, C.B]: return "ab"
        case [C.B, _]: return "b_"
        case _: return "none"
print(g([E(1), E(2)]), g([E(2), E(2)]), g([E(3), E(2)]))
