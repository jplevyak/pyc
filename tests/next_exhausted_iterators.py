class C:
    def __init__(self): self.i = 0
    def __iter__(self): return self
    def __next__(self):
        self.i += 1
        if self.i > 2: raise StopIteration
        return self.i
c = C()
try:
    while True: print(next(c))
except StopIteration as e: print("end", e.value)
l = iter([1])
print(next(l))
try: next(l)
except StopIteration as e: print("end", e.value, repr(e))
for it in (iter("ab"), iter("c")):
    print(next(it))
