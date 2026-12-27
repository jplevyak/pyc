# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
class V:
    def __init__(self, n): self.n = n
    def ck(self, w):
        print(w, self.n)
        if self.n >= 2: raise E(w + str(self.n))
    def __eq__(self, o):
        self.ck("eq")
        return False
    def __hash__(self): return 1
l = [V(1), V(2), V(3)]
try: print(V(9) in l)
except E as e: print("caught", e)
try: print(l.index(V(0)))
except E as e: print("caught", e)
try: print(l.count(V(0)))
except E as e: print("caught", e)
try: print(l.remove(V(0)))
except E as e: print("caught", e)
try: print(V(5) in (V(1), V(2)))
except E as e: print("caught", e)
try: print(l == [V(1), V(2), V(4)])
except E as e: print("caught", e)
try: print((V(1), V(2), V(3)) == (V(1), V(2), V(3)))
except E as e: print("caught", e)
try: print(V(0) not in l)
except E as e: print("caught", e)
