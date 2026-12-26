class B:
    def g(self, x): return "g" + x
    def h(self, x): return "h" + x
class D(B):
    def h(self, x): return "dh" + super().h(x)
    alias = B.g
class E:
    def g(self, x): return "eg" + x
def gen(objs):
    for o in objs:
        yield o.g
d = D(); e = E()
fs = [d.g, d.h, e.g, B().h]
for f in fs: print(f("x"))
m = fs[2]
print(m("q"), fs[1]("r"))
fs2 = {1: d.h, 2: e.g}
print(fs2[1]("a"), fs2.get(2)("b"))
for f in gen([d, e]): print(f("z"))
