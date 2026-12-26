# issues/255: a bound method kept in a variable, its receiver one of two classes.
class B:
    def g(self, x):
        return -1
class A(B):
    def g(self, x):
        return x
for o in [A(), B()]:
    m = o.g
    print(m(1), m(2))
