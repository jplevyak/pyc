class R:
    def __radd__(self, o):
        return "radd"
    def __rmul__(self, o):
        return "rmul"
    def __rsub__(self, o):
        return "rsub"
    def __ror__(self, o):
        return "ror"
    def __gt__(self, o):
        return "gt"
    def __eq__(self, o):
        if isinstance(o, str):
            return NotImplemented
        return True
r = R()
print("s" + r, 1 + r, 2.5 + r, [1] + r, (1, 2) + r, b"x" + r)
print("s" * r, 3 * r, [1] * r, 1 - r, {1} - r, {1} | r, {1: 2} | r)
print(1 < r, "a" < r, [1] < r, (1, 2) < r)
print(1 == r, "a" == r, [1] == r, (1, 2) == r, 1 != r, 2.5 == r, "a" != r)
print(True + r, 1 << 3, 5 // 2, 1 + 2, "a" + "b", [1] + [2], (1, 2) == (1, 2), (1, 2) < (1, 3))

from collections import Counter, OrderedDict, defaultdict, namedtuple
class V:
    def __init__(self, n):
        self.n = n
        self.log = []
    def __add__(self, o):
        self.log.append("add")
        if isinstance(o, V):
            return V(self.n + o.n)
        return NotImplemented
    def __str__(self):
        return "V%d" % self.n
PT = namedtuple("PT", "x y")
class It:
    def __iter__(self):
        return iter([1, 2])
fmt = "%" + "s!"
print(fmt % V(3), "%s" % V(4))
print((1, 2) == PT(1, 2), PT(1, 2) == (1, 2), (1, 2) == PT(1, 3), (0, 1) < PT(1, 2), (1, 2) + PT(3, 4))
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
try:
    w += 3
except TypeError as e:
    print(e, w.log)
def seq(a, b):
    try:
        print(a + b)
    except TypeError as e:
        print(e)
seq("a", V(1))
seq([1], V(1))
seq((1,), V(1))
seq(b"a", V(1))
try:
    print("ab" * V(1))
except TypeError as e:
    print(e)
s = "ab"
try:
    s += V(1)
except TypeError as e:
    print(e)
n = 3
try:
    n -= V(1)
except TypeError as e:
    print(e)
