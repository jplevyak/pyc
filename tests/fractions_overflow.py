# A result past 64 bits raises OverflowError in pyc, where CPython goes on with
# a bigger int. Either way it must not come out as a wrong number.
from fractions import Fraction as F
M = 9223372036854775807
big = F(9223372036854775807)
def t(f):
    try:
        v = f()
        if abs(v.numerator) > M or v.denominator > M:
            raise OverflowError()
        print(v)
    except OverflowError:
        print("does not fit")
t(lambda: big + 1); t(lambda: big * 2); t(lambda: big * big); t(lambda: big / F(1, 2)); t(lambda: F(3) ** 100)
t(lambda: F("1e30")); t(lambda: F("9223372036854775808")); t(lambda: F(1e300)); t(lambda: big - 1); t(lambda: -big); t(lambda: F(1, 3) ** 39)
