# issues/220: namedtuple's field names lay out a tuple, so pyc needs them
# at compile time; a computed list is refused.
from collections import namedtuple

fs = "x y"
P = namedtuple("P", fs)
print(P(1, 2))
