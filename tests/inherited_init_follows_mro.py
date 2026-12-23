# issues/232: a class takes the first __init__ in its MRO. object's, reached
# through a base with none of its own, came first, and the call built a Base.
class Base:
    def __init__(self, n):
        self.n = n
        print("Base", n)
    def who(self):
        return "Base"
class Mixin:
    def who(self):
        return "Mixin"
class Sub(Mixin, Base):
    pass
class SubSub(Sub):
    pass
class Left(Base):
    pass
class Right(Base):
    def __init__(self, n, m=2):
        super().__init__(n)
        print("Right", m)
class Diamond(Left, Right):
    pass
class Other:
    def __init__(self, a, b, c):
        print("Other", a, b, c)
for name, o in [("s", Sub(3)), ("ss", SubSub(4))]:
    print(name, type(o).__name__, o.who(), o.n, isinstance(o, Mixin))
d = Diamond(5, m=6)
print(type(d).__name__, d.who(), d.n)
