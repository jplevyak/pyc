# issues/269: a builtin class as a key, a factory, a default and a field.
from collections import defaultdict
d = defaultdict(str)
d[1] += "x"
e = defaultdict(list)
e[1].append(2)
g = defaultdict(set)
g[1].add(2)
h = defaultdict(bool)
print(d[1], e[1], g[1], h[3], d[5] == "")
f = str
print(f() == "", f is str, isinstance("a", f), type("a") is f)
print(max([3, 20], key=str), min(["b", "a"], key=str), ",".join(map(str, range(3))))
from functools import partial
p = partial(str, 5)
print(p())
class C:
    conv = str
    def __init__(self, f=str): self.f = f
    def go(self, x): return self.f(x)
print(C().go(4), C(repr).go("a"))
print(list(filter(bool, [0, 1, 2])), list(filter(str, ["", "a"])))
def kind(x, t): return isinstance(x, t)
for t in (int, str, list): print(kind(3, t))
