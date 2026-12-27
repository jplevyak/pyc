# issues/270
import sys
class A: pass
g = None
if len(sys.argv) > 0: g = A
print(g is None, g is A)
h = None
if len(sys.argv) > 0: h = str
print(h is None, h is str)
def pick(n, m=2):
    if n == 0: return dict
    if n == 1: return A
    return None
print(pick(0) is None, pick(1) is None, pick(2) is None, pick(0) is dict)
