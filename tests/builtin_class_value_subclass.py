# issues/269: a subclass called through a value is still the subclass.
class D(dict):
    def total(self): return sum(self.values())
for d in map(D, [[(1, 2)], [(3, 4), (5, 6)]]): print(d.total(), type(d).__name__)
class T(set):
    def n(self): return len(self)
for t in map(T, [[1, 2], [3]]): print(t.n(), type(t).__name__)
