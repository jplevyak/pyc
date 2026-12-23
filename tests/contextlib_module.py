import contextlib
from contextlib import closing, suppress, nullcontext, AbstractContextManager
class Res:
    def __init__(self, n):
        self.n = n
        self.open = True
    def close(self):
        self.open = False
        print("close", self.n)
r = Res(1)
with closing(r) as c:
    print(c.open)
print(r.open)
try:
    with closing(Res(2)):
        raise ValueError("v")
except ValueError as e:
    print("caught", e)
with suppress(KeyError):
    print({"a": 1}["b"])
    print("not here")
with suppress(ValueError, IndexError):
    print([1, 2][5])
try:
    with suppress(KeyError, IndexError):
        int("zz")
except ValueError:
    print("not suppressed")
with suppress(LookupError):
    raise KeyError("sub")
with suppress():
    print("empty")
with nullcontext(7) as v:
    print(v)
with nullcontext():
    print("null")
class Timer(AbstractContextManager):
    def __exit__(self, t, v, tb):
        print("timer", v)
        return None
with Timer() as t:
    print(isinstance(t, AbstractContextManager))
@contextlib.contextmanager
def opt(flag=False, *names, sep="-", **extra):
    yield sep.join(names) + str(flag) + str(len(extra))
with opt() as a, opt(True, "x", "y") as b, opt(sep="+", z=1) as c2:
    print(a, b, c2)
