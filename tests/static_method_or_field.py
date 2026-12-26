class A:
    @staticmethod
    def g(x): return str(x)
class B:
    @staticmethod
    def g(x): return "b" + str(x)
class C:
    def __init__(self): self.g = lambda x: "c" + str(x)
class D:
    g = len
for o in [A(), B(), C()]: print(o.g(12))
