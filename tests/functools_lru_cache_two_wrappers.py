# ifa/222: two lru_cache wrappers whose dicts' `_vals` lists met in one
# shared list.append contour, which returns its receiver, so each list's
# element became {int, str}. Must compile and match CPython.
from functools import lru_cache

@lru_cache
def sq(x):
    return x * x
print(sq(4), sq(4), sq.cache_info())

@lru_cache()
def join2(a, b):
    return a + "-" + b
print(join2("x", "y"), join2("x", "y"), join2.cache_info())
