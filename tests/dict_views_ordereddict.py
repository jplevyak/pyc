# issues/240: an OrderedDict's views say so, and are live and ordered too.
from collections import OrderedDict

o = OrderedDict([("b", 1), ("a", 2)])
k = o.keys()
print(k, o.values(), o.items())
o["c"] = 3
print(k, len(k), list(k), list(k), list(reversed(o.items())))
o.popitem(last=False)
print(k, k & {"a", "z"}, o.items() == {"c": 3, "a": 2}.items())
