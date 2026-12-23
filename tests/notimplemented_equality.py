class P:
    def __init__(self, x):
        self.x = x
    def __eq__(self, o):
        if not isinstance(o, P):
            return NotImplemented
        return self.x == o.x
    def __hash__(self):
        return hash(self.x)
class Q:
    def __init__(self, x):
        self.x = x
    def __eq__(self, o):
        if isinstance(o, P):
            return self.x == o.x
        return NotImplemented
print(P(1) == Q(1), P(1) == Q(2), Q(1) == P(1), P(1) != Q(1), P(1) != Q(2))
p = P(5)
print(p == p, p == 5, 5 == p, p != 5, 5 != p, p in [P(4), P(5)], [P(1)] == [P(1)], (P(1), 2) == (P(1), 2))
d = {P(1): "one", P(2): "two"}
print(d[P(2)], P(3) in d, len({P(1), P(1), P(2)}))
print([P(1), P(2)].index(P(2)), [P(1), P(1)].count(P(1)))
r = p.__eq__(3)
print(r is NotImplemented, r is not NotImplemented, r)
r2 = p.__eq__(P(5))
print(r2 is NotImplemented, r2)
