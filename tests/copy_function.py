# A function's copy is the function itself (issues/226). The copy was a
# creation point of the function's own sym: one copy had no type when called,
# two asserted in partial_application (`cs->defs.n == 1`).
import copy

def add1(x):
    return x + 1

def add2(x):
    return x + 2

class Hook:
    def __init__(self, cb, n):
        self.cb = cb
        self.n = n

f = copy.deepcopy(add1)
g = copy.copy(add1)
print(f(1))
print(g(2))
h = copy.copy(add2)
print(h(3))

a = Hook(add1, 1)
b = copy.deepcopy(a)
c = copy.copy(a)
b.n = 5
print(a.n, b.n, c.n, b.cb(10), c.cb(20))
