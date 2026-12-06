# issues/221: Counter, OrderedDict and defaultdict as subclasses of dict.
from collections import Counter, OrderedDict, defaultdict

c = Counter("abracadabra")
print(c, isinstance(c, dict), c["a"], c["z"], len(c), sorted(c), c.most_common(2))
c["z"] += 3
del c["nope"]
print(c.total(), c.get("b", 0), c.pop("z"), "z" in c, list(c.items())[:2], dict(c) == {"a": 5, "b": 2, "r": 2, "c": 1, "d": 1})
d = Counter(a=3, b=1)
print(c + d, c - d, c | d, c & d, -Counter(x=-2), +Counter(y=1, n=-1))
d += Counter(b=4)
print(d, d == Counter(a=3, b=5), d == {"a": 3, "b": 5}, sorted(d.elements()))
m = {}
m.update(c)
print(m, isinstance(c, Counter), type(c).__name__)
o = OrderedDict([("x", 1), ("y", 2), ("z", 3)])
o["w"] = 0
o.move_to_end("x")
print(o, isinstance(o, dict), list(o), o.popitem(), o.popitem(last=False), o)
o.move_to_end("w", last=False)
print(o, list(reversed(o)), o == OrderedDict([("w", 0), ("y", 2)]), o == {"y": 2, "w": 0}, o.copy(), len(o))
print(OrderedDict(), Counter(), dict(o), o.get("y", -1), list(o.keys()), list(o.values()))
g = defaultdict(list)
g["a"].append(1)
g["a"].append(2)
g["b"].append(3)
print(isinstance(g, dict), dict(g), g == {"a": [1, 2], "b": [3]}, len(g), sorted(g), g.default_factory is list)
n = defaultdict(int)
for w in "the cat the hat the".split():
    n[w] += 1
print(dict(n), n["zzz"], "zzz" in n, dict(n.copy()))
