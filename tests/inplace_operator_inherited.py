# issues/254: an inherited __iadd__ wins over the class's own __add__; unary plus.
class K:
    def __init__(self): self.v = 0
    def __add__(self, o): return NotImplemented
class M(K):
    def __iadd__(self, o):
        if o == 9:
            return NotImplemented
        self.v += o
        return self
class N(M):
    def __add__(self, o):
        n = N()
        n.v = 500
        return n
d = N()
e = d
d += 5
print(d.v, d is e)
d += 9
print(d.v, d is e)
print(+7, +d.v, +True, +2.5, -(-0.0), +(-0.0))
class S:
    def __init__(self): self.k = "s"
    def __add__(self, o): return self
    def __sub__(self, o): return self
class S2(S):
    def __isub__(self, o):
        self.k += o
        return self
class S3(S2):
    def __sub__(self, o): return self
s = S3()
s += "a"
s -= "b"
print(s.k)
