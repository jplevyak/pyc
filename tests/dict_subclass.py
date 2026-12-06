# issues/221: a subclass of dict -- methods, attributes, overrides that
# reach dict's through super(), __missing__, and repr through the class.
class Cnt(dict):
    def __missing__(self, key):
        return 0


class Logged(dict):
    def __init__(self, tag):
        super().__init__()
        self.tag = tag
        self.writes = 0

    def __setitem__(self, k, v):
        self.writes += 1
        super().__setitem__(k, v)


class Shown(dict):
    def __repr__(self):
        return "Shown(" + str(len(self)) + ")"


c = Cnt()
c["a"] += 1
c["a"] += 1
print(c["a"], c["zz"], "zz" in c, c, c == {"a": 2}, dict(c), len(c))
l = Logged("t")
l["x"] = 1
l["y"] = 2
print(l, l.tag, l.writes, list(l.items()), isinstance(l, dict), type(l).__name__)
m = {"k": 1}
m.update(l)
print(m, sorted(l), l.pop("x"), l)
s = Shown()
s[1] = 2
print(s, str(s), repr(s), [s])
try:
    print({}["missing"])
except KeyError as e:
    print("KeyError", e)
x = list
print(x is list, x is dict, not x)
