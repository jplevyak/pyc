# issues/173 item 1: stores through cls and in a static method, read by a property and a subclass.
class S:
    total = 0
    @classmethod
    def add(cls, v):
        cls.total += v
        return cls
    @staticmethod
    def reset():
        S.total = 0
    @property
    def double(self):
        return self.total * 2
class T(S):
    def __init__(self):
        super().__init__()
        self.mine = self.total
s = S()
S.add(3).add(4)
t = T()
print(s.total, s.double, t.mine, t.total)
T.add(10)
print(s.total, t.total, T.total, S.total, t.double)
S.reset()
print(s.total, t.total)
