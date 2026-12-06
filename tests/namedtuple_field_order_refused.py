# issues/220: CPython refuses a field without a default after one with a
# default (TypeError at class creation); pyc refuses it at compile time.
from typing import NamedTuple


class P(NamedTuple):
    x: int = 0
    y: int


print(P(1, 2))
