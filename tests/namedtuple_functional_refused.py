# issues/220: the functional form of typing.NamedTuple is not supported;
# the class form is.
from typing import NamedTuple

P = NamedTuple("P", [("x", int)])
print(P(1))
