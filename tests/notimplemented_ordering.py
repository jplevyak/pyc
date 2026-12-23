import functools
@functools.total_ordering
class T:
    def __init__(self, x):
        self.x = x
    def __eq__(self, o):
        if not isinstance(o, T):
            return NotImplemented
        return self.x == o.x
    def __lt__(self, o):
        if not isinstance(o, T):
            return NotImplemented
        return self.x < o.x
print(T(1) < T(2), T(1) <= T(1), T(1) > T(2), T(1) >= T(2), 0 < 1 < 2)
try:
    print(T(1) >= 3)
except TypeError as e:
    print(e)
try:
    print(T(1) < T(2) < 3)
except TypeError as e:
    print(e)
class M:
    def __init__(self, r):
        self.r = r
    def __mul__(self, o):
        if isinstance(o, (int, float)):
            return M(self.r * o)
        if isinstance(o, M):
            return M(self.r * o.r)
        return NotImplemented
    __rmul__ = __mul__
    def __sub__(self, o):
        if not isinstance(o, M):
            return NotImplemented
        return M(self.r - o.r)
print((M(2) * 3).r, (3 * M(2)).r, (2.5 * M(2)).r, (M(2) * M(5)).r, (M(7) - M(3)).r)
m = M(3)
m *= 4
print(m.r)
try:
    m -= 1
except TypeError as e:
    print(e)
try:
    print(1 - m)
except TypeError as e:
    print(e)
try:
    print(m * "ab")
except TypeError as e:
    print(e)
class N:
    def __pow__(self, o):
        return NotImplemented
try:
    print(N() ** 2)
except TypeError as e:
    print(e)
try:
    print(2 ** N())
except TypeError as e:
    print(e)
