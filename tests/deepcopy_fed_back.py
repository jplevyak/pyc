# issues/226: a deepcopy that flows back into what is copied. Each copy used to
# get a CreationSet of its own, and so a new __deepcopy__ contour, without end.
import copy
class K:
    def __init__(self, v):
        self.v = v
class N:
    def __init__(self, kids):
        self.kids = kids
t = N([K(1), K(2.5), K("a")])
t = copy.deepcopy(t)
for k in t.kids:
    print(type(k).__name__)
