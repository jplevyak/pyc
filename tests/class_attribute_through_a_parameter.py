# issues/173 item 1: a store through a parameter that holds a class is refused.
class A:
    n = 1
def setit(c, v):
    c.n = v
setit(A, 5)
print(A.n, A().n)
