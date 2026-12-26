class A:
    def __init__(self): self.v = 7
def pick(i): return A() if i == 0 else None
for i in range(2):
    try:
        o = pick(i)
        o.v = 3
        print(o.v)
    except AttributeError as e: print("AE")
