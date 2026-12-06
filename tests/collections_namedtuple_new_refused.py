# issues/220: a subclass of a namedtuple() and its base are one class in
# pyc, so a __new__ that calls the base's is refused.
from collections import namedtuple


class V(namedtuple("V", "x")):
    def __new__(cls, x=0):
        return super().__new__(cls, x)


print(V())
