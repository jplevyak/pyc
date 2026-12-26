from dataclasses import dataclass
from enum import Enum
import ctypes
@dataclass
class D:
    a: int
    @property
    def twice(self): return self.a * 2
class E(Enum):
    R = 1
class S(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int)]
s = S(4)
print(hasattr(D(2), "twice"), getattr(D(2), "twice", 0), hasattr(D(2), "a"))
print(hasattr(E.R, "value"), hasattr(E.R, "name"), hasattr(E.R, "zz"))
print(hasattr(s, "x"), hasattr(s, "y"), getattr(s, "x", 9))
