# issues/255: a variable that holds None, then a bound method of one of two classes.
class B:
    def g(self): return "B.g"
class C(B):
    def g(self): return "C.g"
import sys
m = None
for i in range(3):
    if m: print(m())
    m = [B(), C()][i % 2].g
cb = C().g if len(sys.argv) > 5 else None
if cb is None: print("none")
