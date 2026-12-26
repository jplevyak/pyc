# issues/254: every operator on a receiver that may be one of two classes.
class V:
    def __init__(self, a): self.a = a
    def __add__(self, o): return self.a + o
    def __sub__(self, o): return self.a - o
    def __mul__(self, o): return self.a * o
    def __truediv__(self, o): return self.a / o
    def __floordiv__(self, o): return self.a // o
    def __mod__(self, o): return self.a % o
    def __pow__(self, o): return self.a ** o
    def __and__(self, o): return self.a & o
    def __or__(self, o): return self.a | o
    def __xor__(self, o): return self.a ^ o
    def __lshift__(self, o): return self.a << o
    def __rshift__(self, o): return self.a >> o
    def __lt__(self, o): return self.a < o
    def __le__(self, o): return self.a <= o
    def __gt__(self, o): return self.a > o
    def __ge__(self, o): return self.a >= o
    def __eq__(self, o): return self.a == o
    def __ne__(self, o): return self.a != o
    def __neg__(self): return -self.a
    def __pos__(self): return +self.a
    def __invert__(self): return ~self.a
class W(V):
    def __add__(self, o): return 100
    def __sub__(self, o): return 101
    def __mul__(self, o): return 102
    def __truediv__(self, o): return 10.5
    def __floordiv__(self, o): return 103
    def __mod__(self, o): return 104
    def __pow__(self, o): return 105
    def __and__(self, o): return 106
    def __or__(self, o): return 107
    def __xor__(self, o): return 108
    def __lshift__(self, o): return 109
    def __rshift__(self, o): return 110
    def __lt__(self, o): return False
    def __le__(self, o): return False
    def __gt__(self, o): return False
    def __ge__(self, o): return False
    def __eq__(self, o): return False
    def __ne__(self, o): return True
    def __neg__(self): return 111
    def __pos__(self): return 112
    def __invert__(self): return 113
for o in [V(9), W(8), V(3)]:
    print(o + 2, o - 2, o * 2, o / 2, o // 2, o % 2)
    print(o & 2, o | 2, o ^ 2, o << 2, o >> 2, o ** 2)
    print(o < 9, o <= 9, o > 3, o >= 3, o == 9, o != 9)
    print(-o, +o, ~o)
