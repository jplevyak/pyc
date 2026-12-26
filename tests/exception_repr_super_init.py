class Two(ValueError):
    def __init__(self, a, b):
        super().__init__(a + b)
        self.a = a
class Msg(Exception):
    def __init__(self, n):
        self.n = n
    def __str__(self): return "n=" + str(self.n)
print(repr(Two("p", "q")), str(Two("p", "q")))
print(str(Msg(4)))
print(repr(Msg(4)))
