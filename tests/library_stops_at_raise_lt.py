# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
class V:
    def __init__(self, n): self.n = n
    def ck(self, w):
        print(w, self.n)
        if self.n >= 2: raise E(w + str(self.n))
    def __lt__(self, o):
        self.ck("lt")
        return True
l = [V(1), V(2), V(3)]
try: print(sorted(l)[0].n)
except E as e: print("caught", e)
try: print(min(l).n)
except E as e: print("caught", e)
try: print(min(l[0], l[1], l[2]).n)
except E as e: print("caught", e)
try: print(l.sort())
except E as e: print("caught", e)
