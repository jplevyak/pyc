class A:
    @staticmethod
    def g(x): return x + 2
class B(A): pass
class C(B):
    @staticmethod
    def g(x): return x + 30
class D(C):
    def g(self, x): return x + 400
class E(D): pass
def run(o, x):
    f = o.g
    return (o.g(x), f(x + 1), f(x + 2))
for o in [A(), B(), C(), D(), E()]: print(run(o, 1))
o = B()
print(o.g is A.g, C().g is C.g, C.g is A.g)
