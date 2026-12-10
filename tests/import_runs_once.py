# issues/196: an imported module's top-level code runs once, on the first
# import that executes -- not where pyc first builds an import of it. A
# module first imported inside a function used to be initialized only by
# that function (here never by the top-level import below, so its globals
# had no type), and again on every call.
print("start")


def use_lazy():
    from initorder_pkg import lazy
    return lazy.bump()


def never_called():
    from initorder_pkg import never
    return never.Y


print("before first call")
print(use_lazy(), use_lazy())
from initorder_pkg import lazy

print(lazy.X, lazy.count, lazy.bump())

from initorder_pkg import cyc_a

print(cyc_a.B_SEEN, cyc_a.cyc_b.A_SEEN)

from initorder_pkg.sub.leaf import L

print(L)
print("end")
