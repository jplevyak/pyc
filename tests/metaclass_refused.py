# issues/207: refused, not ignored.
class M(type):
    pass
class A(metaclass=M):
    pass
A()
