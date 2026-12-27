# issues/270
f = None
import sys
if len(sys.argv) > 0: f = int
print(f is None)
g = [None, str]
print(g[1] is None, g[0] is None)
h = {"a": float, "b": None}
print(h["a"] is None)
class K: conv = None
k = K()
print(k.conv is None)
k.conv = int
print(k.conv is None)
if k.conv is not None: print(k.conv("5"))
def o(c=None): return c is None
print(o(), o(int))
