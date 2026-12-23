# A number on the left of a user class's reflected operator (issues/207):
# CPython's int and float return NotImplemented for it and the right
# operand's __rop__ runs. pyc refused to compile it.


class V:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __mul__(self, k):
        return V(self.x * k, self.y * k)

    def __rmul__(self, k):
        return self * k

    def __radd__(self, k):
        return "radd " + str(k)

    def __rsub__(self, k):
        return "rsub " + str(k)

    def __rtruediv__(self, k):
        return "rtruediv " + str(k)

    def __rfloordiv__(self, k):
        return "rfloordiv " + str(k)

    def __rmod__(self, k):
        return "rmod " + str(k)

    def __rpow__(self, k):
        return "rpow " + str(k)

    def __repr__(self):
        return "V(" + str(self.x) + ", " + str(self.y) + ")"


v = V(1, 2)
print(3 * v, v * 3)
print(3 + v, 3 - v, 3 / v, 3 // v, 3 % v, 3 ** v)
print(2.5 + v, 2.5 - v, 2.5 / v, 2.5 // v, 2.5 % v, 2.5 ** v)
w = V(1.0, 2.0)
print(1.5 * w, w * 1.5)
print(2 + 3, 2 * 2.5, 7 // 2, 7 % 4, 2 ** 5, 3 * "ab", 2 * [1], 7.5 // 2, 1 / 4)
