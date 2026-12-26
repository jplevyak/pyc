# issues/173 item 1: an attribute only a store on the class makes, or a store nothing reaches.
class A:
    pass
class P:
    def __init__(self):
        self.n = 3
a = A()
try:
    print(a.n)
except AttributeError as e:
    print("no", e)
A.n = 5
print(a.n, A.n, P().n)
class B(A):
    pass
b = B()
A.n = 6
print(b.n, B.n)
class W:
    def __init__(self):
        self.n = 1
def never():
    W.n = 0
print(W().n, "w")
class U:
    k = 0
    def __init__(self):
        self.n = 1
def reset():
    global U
    U.k += 2
u = U()
reset()
U.n = 9
print(u.k, u.n, U.n)
