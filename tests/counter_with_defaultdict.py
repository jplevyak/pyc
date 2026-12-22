# issues/207: a Counter and a defaultdict(int) in one program. `not
# self.default_factory` put the class `int` where C needs a value.
from collections import Counter, defaultdict
c = Counter("aab")
print(c, c.pop("a"), c.pop("z", 0), c)
d = defaultdict(int)
d[1] += 2
print(d[1], d[5], dict(d))
g = defaultdict(list)
g["x"].append(1)
print(g["x"], g["y"], len(g))
n = defaultdict(None, {1: 2})
try:
    print(n[1], n[7])
except KeyError as err:
    print("KeyError", err)
