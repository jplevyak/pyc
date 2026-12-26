class A:
    def __init__(self): self.v = 7
    def g(self, x): return x + 2
def pick(i): return A() if i == 0 else None
for i in range(2):
    try: print(pick(i).g(i))
    except AttributeError as e: print("AE", e)
