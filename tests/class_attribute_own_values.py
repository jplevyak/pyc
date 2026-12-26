# issues/173 item 1: an instance's value, then its class's, then the base's, at each read.
class A:
    n = 1
    def set(self, v):
        self.n = v
    def add(self):
        self.n += 1
        return self.n
class B(A):
    n = 10
class C(B):
    pass
a, b, c = A(), B(), C()
A.n = 2
print(a.n, b.n, c.n, C.n)
B.n = 20
print(a.n, b.n, c.n, C.n)
C.n = 30
print(a.n, b.n, c.n, C.n)
c.set(7)
B.n = 21
C.n = 31
print(a.n, b.n, c.n, C().n, C.n)
print(a.add(), a.add(), A.n, A().n)
for o in [a, b, c, A()]:
    print(o.n)
