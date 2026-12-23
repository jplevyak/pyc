from collections import Counter, OrderedDict, defaultdict, namedtuple
class V:
    def __init__(self, n):
        self.n = n
        self.log = []
    def __add__(self, o):
        self.log.append("add")
        if isinstance(o, V):
            return V(self.n + o.n)
    def __str__(self):
        return "V%d" % self.n
P = namedtuple("P", "x y")
class It:
    def __iter__(self):
        return iter([1, 2])
fmt = "%" + "s!"
print(fmt % V(3), "%s" % V(4))
print((1, 2) == P(1, 2), P(1, 2) == (1, 2), (1, 2) == P(1, 3), (0, 1) < P(1, 2), (1, 2) + P(3, 4))
print({"a": 1} == Counter("a"), Counter("a") == {"a": 1}, {1: 2} == OrderedDict([(1, 2)]))
dd = defaultdict(int)
dd[3] += 1
print({3: 1} == dd, dd == {3: 1})
l = [0]
l += It()
print(l)
v = V(1)
w = v
v += V(2)
print(v, w.log)
if False:
    w += 3
if False:
    print(w.log)
