class Reg:
    items = []
    @classmethod
    def create(cls, n):
        o = cls(n)
        cls.items.append(o)
        return o
    def __init__(self, n): self.n = n
    def show(self): return self.label() + str(self.n)
    @staticmethod
    def label(): return "reg"
class Sub(Reg):
    @classmethod
    def create(cls, n): return super().create(n * 2)
    @staticmethod
    def label(): return "sub"
class Sub2(Sub):
    @classmethod
    def create(cls, n): return super().create(n + 1)
print(Reg.create(1).show(), Sub.create(1).show(), Sub2.create(1).show())
for o in list(Reg.items): print(o.create(5).show())
print(len(Reg.items))
