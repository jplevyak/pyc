# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
class V:
    def __init__(self, n): self.n = n
    def ck(self, w):
        print(w, self.n)
        if self.n >= 2: raise E(w + str(self.n))
    def __add__(self, o):
        self.ck("add")
        return self
l = [V(1), V(2), V(3)]
try: print(sum(l, V(5)).n)
except E as e: print("caught", e)
try: print(sum([V(1), V(2)], V(1)).n)
except E as e: print("caught", e)
