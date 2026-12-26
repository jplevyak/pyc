class A:
    def __init__(self): self._x = 1
    @property
    def x(self): return self._x
    @x.setter
    def x(self, v): self._x = v
def pick(i): return A() if i else None
for i in range(2):
    try: print(pick(i).x)
    except AttributeError as e: print(e)
    try:
        o = pick(i); o.x = 4; print(o.x)
    except AttributeError: print("set")
    try: print(getattr(pick(i), "x"))
    except AttributeError as e: print(e)
def gen(i):
    yield 1
    yield pick(i).x
try:
    for v in gen(0): print(v)
except AttributeError as e: print("gen", e)
f = lambda o: o.x
try: print(f(pick(1)), f(pick(0)))
except AttributeError as e: print("lam", e)
try: print([o.x for o in [A(), None]])
except AttributeError as e: print("comp", e)
