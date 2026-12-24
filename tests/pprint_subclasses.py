# pprint: dict subclasses, keys with no order and a PrettyPrinter subclass
# (issues/207).
from pprint import pp, pprint, PrettyPrinter
class D(dict):
    def __repr__(self): return "D with its own long text"
class E(dict): pass
d = D(); d["k"] = 1
sub = E(); sub["one"] = 1; sub["two"] = 2
pprint(d, width=10)
pprint(sub, width=10)
pprint({1.5: 2, 0.5: 1}, width=4)
pprint({"b", "a"}, width=3)
class K:
    def __init__(self, n): self.n = n
    def __repr__(self): return "K%d" % self.n
pp({K(2): "two", K(1): "one"}, width=6)
class Upper(PrettyPrinter):
    def format(self, object, context, maxlevels, level):
        if isinstance(object, str):
            return object.upper(), True, False
        return super().format(object, context, maxlevels, level)
Upper(width=12).pprint(["one", "two", "three"])
