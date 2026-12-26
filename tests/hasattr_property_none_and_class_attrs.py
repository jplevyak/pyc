def pick(i):
    class A:
        @property
        def x(self): return 1
    return A() if i else None
print(hasattr(pick(1), "x"), hasattr(pick(0), "x"), getattr(pick(0), "x", 9), getattr(pick(1), "x", 9))
class S:
    x = 5
    @staticmethod
    def s(): return 1
    @classmethod
    def c(cls): return 1
print(hasattr(S, "x"), hasattr(S(), "s"), hasattr(S(), "c"), hasattr(S(), "z"), hasattr(S, "s"))
