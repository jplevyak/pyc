# issues/196: `Base.__init__(self)` where no class in Base's MRO defines
# __init__ reaches CPython's object.__init__, which does nothing. pyc
# refused it ("illegal call argument type") because its object had none.
class B:
    def f(self):
        return 1


class C(B):
    def __init__(self, x):
        B.__init__(self)
        self.x = x


class D(B):
    def __init__(self, x):
        object.__init__(self)
        super().__init__()
        self.x = x


class E:
    pass


print(C(3).x, C(3).f(), D(4).x, D(4).f(), type(E()).__name__)
