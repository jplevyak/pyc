# issues/207: abc. A class with an abstract method left cannot be
# instantiated, and its __init__ does not run.
import abc
from abc import ABC, ABCMeta, abstractmethod


class Shape(ABC):
    def __init__(self, name):
        print("init", name)
        self.name = name

    @abstractmethod
    def area(self):
        """The area."""

    @property
    @abstractmethod
    def sides(self):
        ...

    def describe(self):
        return "%s with %d sides, area %s" % (self.name, self.sides, self.area())


class Square(Shape):
    def __init__(self, s):
        super().__init__("square")
        self.s = s

    def area(self):
        return self.s * self.s

    @property
    def sides(self):
        return 4


class Half(Shape):
    def area(self):
        return 1


class Tri(Half):
    @property
    def sides(self):
        return 3

    def area(self):
        return super().area() + 1


class Meta(metaclass=ABCMeta):
    @abc.abstractmethod
    def run(self):
        return "base run"

    @classmethod
    @abstractmethod
    def make(cls):
        pass

    @staticmethod
    @abstractmethod
    def helper(x):
        pass


class Impl(Meta):
    def run(self):
        return "impl+" + super().run()

    @classmethod
    def make(cls):
        return cls()

    @staticmethod
    def helper(x):
        return x + 1


class Mixin:
    def area(self):
        return 7

    @property
    def sides(self):
        return 0


class Mixed(Mixin, Shape):
    pass


class Plain:
    @abstractmethod
    def f(self):
        return 5


class Empty(ABC):
    pass


def attempt(f):
    try:
        f()
        print("made")
    except TypeError as e:
        print("TypeError:", e)


attempt(lambda: Shape("x"))
attempt(lambda: Half("x"))
attempt(lambda: Meta())
attempt(lambda: Impl())
attempt(lambda: Empty())
for sh in [Square(3), Tri("tri"), Mixed("mixed")]:
    print(sh.describe())
print(Impl.make().run(), Impl.helper(3), Plain().f())
print(isinstance(Square(2), Shape), issubclass(Tri, Half), isinstance(Impl(), Meta))
try:
    h = Half("late")
    print(h.area())
except TypeError as e:
    print("caught", e)
