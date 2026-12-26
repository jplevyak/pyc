class A:
    @classmethod
    def mk(cls, *a, **k): return (cls.__name__, a, sorted(k.items()))
class B(A):
    @classmethod
    def mk(cls, *a, **k): return ("B>", super().mk(*a, **k))
for o in [A(), B()]: print(o.mk(1, 2, z=3))
print(B.mk(5, q=1))
