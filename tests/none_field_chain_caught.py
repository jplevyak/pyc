class N:
    def __init__(self, v, nxt=None): self.v = v; self.nxt = nxt
    def last(self):
        n = self
        while n.nxt is not None: n = n.nxt
        return n
    def third(self): return self.nxt.nxt.v
l = N(1, N(2))
try: print(l.third())
except AttributeError as e: print("no third:", e)
print(l.last().v)
l.nxt.nxt = N(3)
print(l.third())
try: l.nxt.nxt.nxt.v += 5
except AttributeError as e: print(e)
