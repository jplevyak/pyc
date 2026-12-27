# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
class V:
    def __init__(self, n): self.n = n
    def ck(self, w):
        print(w, self.n)
        if self.n >= 2: raise E(w + str(self.n))
    def __hash__(self):
        self.ck("hash")
        return 1
    def __eq__(self, o): return self.n == o.n
l = [V(1), V(2), V(3)]
try: print({V(1): 1, V(2): 2})
except E as e: print("caught", e)
try: print(V(2) in {V(1): 1})
except E as e: print("caught", e)
try: print(set(l))
except E as e: print("caught", e)
try: print(V(3) in set([V(1)]))
except E as e: print("caught", e)
try: print(dict([(V(1), 1), (V(3), 2)]))
except E as e: print("caught", e)
try: print({V(1): 1}.get(V(2)))
except E as e: print("caught", e)
