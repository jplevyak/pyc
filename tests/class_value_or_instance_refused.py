# issues/258: a value that is a class or an instance has no one way to read its attribute.
class A:
    n = 1
class B:
    n = 2
def f(x):
    return x.n
b = B()
b.n = 7
print([f(x) for x in [A, b]])
