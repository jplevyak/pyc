# issues/173 item 1: getattr and copies of an instance.
import copy
class A:
    n = 1
a = A()
b = copy.copy(a)
a.n = 5
c = copy.copy(a)
A.n = 2
print(a.n, b.n, c.n)
print(hasattr(a, "n"), getattr(a, "n"), getattr(b, "n", 0))
