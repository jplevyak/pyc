# issues/173 item 1: two bases, and a diamond.
class M1:
    n = 1
class M2:
    m = 2
class D(M1, M2):
    pass
d = D()
M1.n = 5
M2.m = 6
print(d.n, d.m, D.n, D.m)
class X:
    k = 1
class Y(X):
    pass
class Z(X):
    k = 3
class V(Y, Z):
    pass
v = V()
X.k = 8
Z.k = 9
print(v.k, V.k, Y().k)
