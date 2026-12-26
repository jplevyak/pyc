# issues/256: __new__ and __init__ each fill their own defaults.
class P:
    def __new__(cls, x, y=2):
        o = object.__new__(cls)
        o.s = x + y
        return o
    def __init__(self, x, y=3):
        self.x = x
        self.y = y
class Q(P):
    def __init__(self, x):
        super().__init__(x, 9)
print(P(1).s, P(1).y, P(1, 5).s, P(4, 6).y)
q = Q(7)
print(q.s, q.x, q.y, type(q).__name__)
print(P.__new__(P, 1, 1).s)
