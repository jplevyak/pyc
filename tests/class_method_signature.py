class A:
    @staticmethod
    def g(x, y=2, *r, k=5, **kw): return (x, y, len(r), k, len(kw))
    @classmethod
    def h(cls, x, y=2, *r, k=5, **kw): return (cls.__name__, x, y, len(r), k, len(kw))
class B(A): pass
for o in [A(), B()]:
    print(o.g(1), o.g(1, 3, 4, 5, k=6, z=7))
    print(o.h(1), o.h(1, 3, 4, 5, k=6, z=7), o.h(y=1, x=9))
print(A.g(1), B.h(2))
