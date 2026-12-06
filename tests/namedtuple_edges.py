# issues/220: a NamedTuple with no fields, and a default naming a module global.
from typing import NamedTuple

DEF = 7


class E(NamedTuple):
    pass


class One(NamedTuple):
    n: int = DEF


e = E()
print(e, len(e), e == (), One(), One(2), One().n, One._fields, E._fields)
