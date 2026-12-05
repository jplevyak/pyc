# issues/219: type(x) and x.__class__ are the class of x, a constant when x
# has one class and read through x's class tag when x is a union.
import sys

class A:
    def f(self): return 1

class B:
    def f(self): return 2

a = A()
b = B()
print(type(a) is A, type(a) is B, a.__class__ is A)
x = a if len(sys.argv) > 5 else b
print(type(x) is A, type(x) is B, x.__class__ is B)
print(type(a) is type(A()), type(a) is type(b))
n = 0
for y in [a, b, A(), B(), A()]:
    if type(y) is A:
        n += 1
print(n)
