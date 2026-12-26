class A:
    def __init__(self): self.v = 1
def pick(i): return A() if i else None
def f(o): return getattr(o, "v")
def g(o): return getattr(o, "v", 5)
for i in (1, 0):
    try: print(f(pick(i)))
    except AttributeError as e: print(e)
    print(g(pick(i)))
