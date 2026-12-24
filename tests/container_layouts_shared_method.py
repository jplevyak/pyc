# issues/241: one function read two containers of one class whose elements lie
# differently: a list of int (8 bytes each) and `[None, 4]` (16, with a None
# flag), or tuples whose first position is an int or an optional one. Each read
# gives an int, so nothing but the layout keeps the two apart in clone.
def add(E, a, b):
    ln = None
    if a and b > 0:
        ln = b
    E.append((1, a, ln, "m"))
def lz(t) -> int:
    if t[2] is not None:
        return t[2] + 1
    return 0
E = []
add(E, None, 0)
add(E, "x", 12)
print([lz(e) for e in E])
items = [None, 4]
print(items[1] + 1 if items[1] is not None else 0)
def mid(t):
    r = t[1]
    if r == 99:
        print("never", len(t))
    return r
def odd(n):
    return n * 2 + 1
def big(n):
    if n > 2:
        return n
    return None
a = (odd(1), odd(2), "a")
b = (big(5), odd(3), "b")
c = (big(1), odd(4), "c")
print(mid(a), mid(b), mid(c))
s = {a, (odd(0), odd(9), "z")}
print(sorted(mid(x) for x in s))
def drop(xs, k):
    if k > 1:
        drop(xs, k - 1)
    if len(xs) > 1:
        del xs[0]
def grow(xs, k):
    if k > 1:
        grow(xs, k - 1)
    xs.append(k * 2)
nums = [n * 7 for n in range(5)]
opts = [None, 7, None, len(nums)]
grow(nums, 3)
grow(opts, 2)
drop(nums, 2)
drop(opts, 2)
print(nums, opts)
