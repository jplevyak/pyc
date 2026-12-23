from contextlib import contextmanager
class Base:
    @contextmanager
    def ctx(self, n):
        print("base in", n)
        yield n
        print("base out")
class Sub(Base):
    @contextmanager
    def ctx(self, n):
        print("sub in")
        with super().ctx(n + 1) as v:
            yield v * 10
        print("sub out")
for ob in [Base(), Sub()]:
    with ob.ctx(1) as v:
        print(v)
def outer(k):
    @contextmanager
    def loc(a):
        yield a + k
    with loc(5) as z:
        return z
print(outer(3))
cm = Base().ctx(4)
with cm as q: print(q)
@contextmanager
def once():
    x = yield
    print("resumed", x)
with once() as o: print(o)
def find(xs):
    for x in xs:
        with Base().ctx(x) as y:
            if y > 1: return y
print(find([1, 2, 3]))
