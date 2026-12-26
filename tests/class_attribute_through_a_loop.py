# issues/173: c.n += 1, c a loop variable that holds a class, stores on that class.
class A:
    n = 1
class B(A): pass
class C(A):
    n = 3
A.n = 5
for c in [A, B, C]:
    print(c.n, c().n)
    c.n += 1
print(A.n, B.n, C.n)
class P: 
    n = 1
class Q: pass
class R(P): pass
class S(R): pass
class T(R, Q): pass
def bump(k):
    k.n += 10
P.n = 2
for k in [P, R, S, T]:
    bump(k)
    print(P.n, R.n, S.n, T.n)
d = S()
d.n = 0
print(d.n, S().n, S.n)
bump(d)
print(d.n, S.n)
