# issues/268
class S:
    def __init__(self, n): self.n = n
    def __iter__(self): return self
    def __next__(self):
        if self.n == 0: raise ValueError("bad")
        self.n -= 1
        return self.n
class MyStop(StopIteration): pass
class T:
    def __init__(self, n): self.n = n
    def __iter__(self): return self
    def __next__(self):
        if self.n == 0: raise MyStop("mine")
        self.n -= 1
        return self.n
try: next(S(0))
except ValueError as e: print(e)
try:
    for x in S(1): print(x)
except ValueError as e: print(e)
try: next(T(0))
except MyStop as e: print("my", e.value)
for x in T(2): print(x)
class Never:
    def __iter__(self): return self
    def __next__(self): raise StopIteration
class S2:
    def __init__(self, n): self.n = n
    def __iter__(self): return self
    def __next__(self):
        if self.n == 0: raise StopIteration
        self.n -= 1
        return self.n
try: next(S2(0))
except StopIteration as e: print("stop", e.value)
try: next(Never())
except StopIteration as e: print("stop", e.value)
