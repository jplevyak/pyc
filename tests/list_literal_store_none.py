# issues/246: None stored at a constant position of a list literal laid out as
# a record, whose field there is a pointer: a string, a list, an instance, a
# tuple. The C store had no cast.
class P:
    def __init__(self, n):
        self.n = n
def put(xs, i, v):
    if i > 90:
        print("far")
    xs[i] = v
s = ["d", None]
put(s, 1, None)
put(s, 0, "z")
print(s, s[1] is None)
put(s, 0, None)
print(s)
t = ["c", "b"]
t[1] = None
print(t, t[0])
ps = [P(1), P(2)]
put(ps, 0, None)
print(ps[0] is None, ps[1].n)
ls = [[1, 2], [3]]
put(ls, 1, None)
print(ls)
ts = [(1, "a"), (2, "b"), (3, "c")]
ts[-1] = None
put(ts, 0, None)
print(ts)
bs = [b"x", b"y"]
put(bs, 1, None)
print(bs)
ds = [{1: 2}, {3: 4}]
put(ds, 0, None)
print(ds)
