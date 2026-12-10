# frozenset (issues/196): a hashable set of its own type, as shedskin uses
# it -- a dict keyed on frozensets of tuples, built from a set and empty.
class C:
    def __init__(self, n):
        self.n = n


a, b = C(1), C(2)
paths = [[(a, 0), (b, 0)], [(b, 0), (a, 0)], [(a, 1)]]
prt = {}
for p in paths:
    ts = set()
    ts.update(p)
    k = frozenset(ts)
    if k not in prt:
        prt[k] = []
    prt[k].append(len(p))
print(len(prt), sorted(len(v) for v in prt.values()))

e = frozenset()
print(e, len(e), bool(e), e == frozenset([]))
f = frozenset([3, 1, 2, 3])
print(len(f), 2 in f, 5 in f, sorted(f))
g = frozenset([2, 3, 4])
print(sorted(f | g), sorted(f & g), sorted(f - g), sorted(f ^ g))
print(isinstance(f, frozenset), isinstance(f, set), isinstance({1}, frozenset))
print(f == frozenset([1, 2, 3]), f != g, hash(f) == hash(frozenset([2, 3, 1])))
print(frozenset([7]), frozenset("aab") == frozenset("ba"))
s = {1, 2, 3}
print(type(f | s) is frozenset, type(s | f) is set, s == f)
