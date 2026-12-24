# issues/245: a list literal's own positions count towards its element type. A
# list written at a run-time index took the type of what was written alone, so
# `[None, 7]` became a list of int: C that did not compile, and on LLVM a None
# that read back as 0.
def put(xs, i, v):
    if i > 90:
        print("far")
    xs[i] = v
    if v == 99:
        put(xs, i - 1, v + 1)
nums = [n * 3 for n in range(4)]
opts = [None, len(nums), None, 2]
put(nums, 1, 50)
put(opts, 2, 60)
print(nums, opts, opts[0] is None)
# A literal whose positions were widened to an optional number, which no
# variable holds: the struct's fields had no C type.
def snd(xs):
    r = xs[1]
    if r == 99:
        print("never", len(xs))
    return r
def odd(n):
    return n * 2 + 1
ints = [odd(e) for e in range(3)]
oints = [None, odd(3), odd(4)]
fl = [None, 2.5, odd(4) * 0.5]
fs = [odd(e) * 0.5 for e in range(3)]
print(snd(ints), snd(oints), snd(fl), snd(fs))
class A:
    def __init__(self): self.n = 1
lb = [None, A(), None, A()]
put(lb, 2, A())
print(lb[0] is None, lb[1].n)
lc = [1.5, None, 2.5]
put(lc, 0, 0.5)
print(lc)
le = [None, None, None]
put(le, 1, 4)
print(le, le[1])
lf = ["a", None]
put(lf, 1, "b")
print(lf)
lg = [(1, 2), None]
put(lg, 1, (3, 4))
print(lg)
# The value at a constant position, read from such a list.
def at(xs, i):
    r = xs[i]
    return r
x2 = [None, 5.5, None, None]
put(x2, 0, 6.5)
print(at(x2, 1))
put(x2, 1, 9.5)
print(x2)
