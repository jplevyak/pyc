# issues/207: refused, not ignored.
class B:
    pass
class A(B, flag=True):
    pass
A()
