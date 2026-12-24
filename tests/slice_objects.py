# issues/241: slice objects have CPython's start, stop and step, None for a
# bound that was not given, whether built by slice() or by a subscript.
import sys


class Echo:
    def __getitem__(self, k):
        return k


class Seq:
    def __init__(self, xs):
        self.xs = xs

    def __getitem__(self, k):
        if isinstance(k, slice):
            return Seq(self.xs[k])
        return self.xs[k]

    def __setitem__(self, k, v):
        self.xs[k] = v

    def __delitem__(self, k):
        del self.xs[k]

    def __len__(self):
        return len(self.xs)


e = Echo()
print(e[1:], e[:2], e[::3], e[:], e[1:2:3])
print(e["a":"b"], e[1.5:])
s = slice(None, 3)
print(s.start, s.stop, s.step, s)
print(slice(4), slice(4, None), slice(1, 9, 2))
print(slice(1, 2) == slice(1, 2), slice(1, 2) != slice(1, 3), e[1:2] == slice(1, 2))
print(len({e[1:2]: 1, slice(1, 2): 2}))

print("abcdef"[s], b"abcdef"[s], (1, 2, 3, 4)[s], [1, 2, 3, 4][s], bytearray(b"abcd")[s])
xs = [0, 1, 2, 3, 4, 5]
xs[slice(1, 3)] = [10, 20, 30]
del xs[slice(None, 1)]
print(xs)


def cut(xs, lo, hi):
    return xs[lo:hi]


print(cut(xs, 1, 3), cut(xs, None, 2), cut(xs, 3, None), "hello"[None:2])

q = Seq([1, 2, 3, 4, 5])
print(q[1:3].xs, q[::2].xs, q[-2:].xs, q[0])
q[1:3] = [70, 80, 90]
del q[0:1]
print(q.xs)

print(slice(None, None, -1).indices(5), slice(1, 100).indices(10), slice(-3, None).indices(10))
print(slice(5, 1, -2).indices(4), slice(-100, -1).indices(3))
try:
    slice(1, 2, 0).indices(5)
except ValueError as err:
    print(err)

for k in [e[1:], e[:2], e[::3]]:
    print(k, k.indices(10))

# One variable, two clones of a class: `stop` is always None in one and an int
# in the other. Reading both through the first's layout printed None.
n = len(sys.argv)
c = e[n:] if n > 5 else e[:n]
print(c, c == slice(None, 1), c.stop)
