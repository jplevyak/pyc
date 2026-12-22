# issues/226: deepcopy_fed_back.py in a loop, then copied and grown again.
import copy
class K:
    def __init__(self, v):
        self.v = v
class N:
    def __init__(self, kids):
        self.kids = kids
t = N([K(1), K(2.5), K("a")])
for i in range(3):
    t = copy.deepcopy(t)
u = copy.deepcopy(t)
u.kids.append(K([1]))
for k in t.kids:
    print(type(k).__name__)
print(len(t.kids), len(u.kids))
