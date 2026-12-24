# ifa/231: the same across a base class and its subclass, which share one
# __init__: a user's own, and a dict beside an OrderedDict.
from collections import OrderedDict


class Pair:
    def __init__(self):
        self.ks = []
        self.vs = []

    def put(self, k, v):
        self.ks.append(k)
        self.vs.append(v)

    def last(self):
        return (self.ks[-1], self.vs[-1])


class Named(Pair):
    def name(self):
        return "named"


a = Pair()
a.put(1, "a")
b = Named()
b.put("b", 2)
print(a.last(), b.last(), b.name())

d = {1: "a", 2: "b"}
o = OrderedDict([("b", 1), ("a", 2)])
print(d.items(), list(d.items()))
print(o.items(), list(o.items()))
