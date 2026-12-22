# copy.copy and copy.deepcopy of a bound method and of a class (issues/227).
import copy

class Account:
    kind = 1

    def __init__(self, k):
        self.k = k

    def plus(self, x):
        return x + self.k

    def get(self):
        return self.k

class Hook:
    def __init__(self, cb):
        self.cb = cb

class Loud(Account):
    def get(self):
        return -self.k

# A bound method's copy is itself; its deepcopy has its own receiver.
a = Account(3)
f = copy.deepcopy(a.plus)
g = copy.copy(a.plus)
h = copy.deepcopy(a.get)
h2 = copy.deepcopy(h)
a.k = 100
print(f(1), g(1), h(), h2())

# Held by an object that is itself copied.
p = Hook(a.plus)
q = copy.deepcopy(p)
r = copy.copy(p)
a.k = 7
print(p.cb(1), q.cb(1), r.cb(1))

b = Loud(5)
bf = copy.deepcopy(b.get)
b.k = 6
print(bf(), b.get())

# A class's copy is the class.
C = copy.deepcopy(Account)
D = copy.copy(Account)
print(C is Account, D is Account, C(9).k, D(10).plus(1))
print(copy.deepcopy(int)("4") + 1)

# A nested function that captures a variable is not deep-copied.
def make(k):
    box = [k]
    def inner(x):
        return x + box[0]
    return box, inner

box, fn = make(3)
fn2 = copy.deepcopy(fn)
box[0] = 50
print(fn(1), fn2(1))

# A class's own __deepcopy__ answers for its instances, wherever they are
# held, and `cls.__deepcopy__` still names it.
class Own:
    def __init__(self, k):
        self.k = k

    def __deepcopy__(self, memo=None):
        return Own(self.k + 1)

class Holder:
    def __init__(self, o):
        self.o = o
        self.items = [o, o]

def by_class(cls, x):
    return cls.__deepcopy__(x)

o = Own(1)
ho = Holder(o)
hc = copy.deepcopy(ho)
print(hc.o.k, hc.items[0].k, ho.o.k, copy.deepcopy((o, 2))[0].k)
print(by_class(Own, o).k, Own.__deepcopy__(o).k)
print(hasattr(ho, '__deepcopy__'), hasattr(o, '__deepcopy__'))
