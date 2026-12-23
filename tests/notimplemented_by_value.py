class A:
    def __init__(self, n):
        self.n = n
    def __add__(self, o):
        if o > 10:
            return NotImplemented
        return A(self.n + o)
    def __or__(self, o):
        print("or", o)
        return NotImplemented
def go(a, k):
    try:
        print((a + k).n)
    except TypeError as e:
        print(e)
go(A(1), 5)
go(A(1), 50)
a = A(2)
try:
    a |= 3
except TypeError as e:
    print(e)
class B:
    def __init__(self, n):
        self.n = n
    def __lt__(self, o):
        if isinstance(o, B):
            return self.n < o.n
        return NotImplemented
    def __gt__(self, o):
        return "gt"
print(sorted([B(3), B(1), B(2)])[0].n, min(B(4), B(2)).n, B(1) < A(1) if False else 0, 5 < B(3))
class Sub(B):
    def __eq__(self, o):
        return NotImplemented
    __hash__ = None
s = Sub(1)
print(s == s, s == Sub(1), s != Sub(1), s != s, [s] == [s], s in [Sub(1), s])
