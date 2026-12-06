# issues/220: namedtuple() is supported at module level (or as a class's
# base); one made inside a function is refused.
from collections import namedtuple


def f():
    P = namedtuple("P", "x y")
    return P(1, 2)


print(f())
