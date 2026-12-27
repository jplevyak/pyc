# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
class V:
    def __init__(self, n): self.n = n
    def ck(self, w):
        print(w, self.n)
        if self.n >= 2: raise E(w + str(self.n))
    def __bool__(self):
        self.ck("bool")
        return False
l = [V(1), V(2), V(3)]
try: print(any(l))
except E as e: print("caught", e)
try: print(all([V(3), V(1)]))
except E as e: print("caught", e)
try: print(list(filter(None, l)))
except E as e: print("caught", e)
