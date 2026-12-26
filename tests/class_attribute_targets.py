# issues/173 item 1: tuple, chained and loop targets.
class A:
    n = 1
    x, y = 2, 3
    a = b = 4
A.x, A.y = 20, 30
A.b = 40
w = A()
A.n = 1.5 if len("a") == 2 else 7
print(w.x, w.y, w.a, w.b, w.n)
for A.n in range(3):
    pass
print(w.n)
