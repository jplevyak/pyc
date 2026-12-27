# issues/268
class C:
    def __init__(self, n): self.i = 0; self.n = n
    def __iter__(self): return self
    def __next__(self):
        self.i += 1
        print("  next", self.i)
        if self.i > self.n: raise StopIteration("why")
        return self.i
c = C(1)
print(next(c))
try: next(c)
except StopIteration as e: print(e.value)
try: c.__next__()
except StopIteration as e: print(e.value)
c = C(2)
for x in c: print(x)
print(next(c, 7))
for x in c: print(x)
try: print(next(c))
except StopIteration: print("stop")
print(list(C(2)), 2 in C(3), next(C(0), 5))
