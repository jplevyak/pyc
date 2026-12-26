# issues/256: object.__new__ refuses extra arguments, and an abstract class.
class A:
    def __new__(cls, *args, **kwargs):
        return super().__new__(cls, *args, **kwargs)
print(type(A()).__name__)
try:
    A(1)
except TypeError as e:
    print("TypeError", e)
from abc import ABC, abstractmethod
class Base(ABC):
    def __new__(cls):
        print("new", cls.__name__)
        return super().__new__(cls)
    @abstractmethod
    def f(self):
        pass
class D(Base):
    def f(self): return 1
print(D().f())
try:
    Base()
except TypeError as e:
    print(e)
