# issues/241: a literal past C's int, where the value may also be None. It was
# written as a C `long`, which the {None, int} type refuses.
import sys


def low(x):
    if x:
        return -2147483648
    return None


def high(x):
    if x:
        return 5000000000
    return None


n = len(sys.argv)
print(low(n > 0), low(n > 9), high(n > 0), high(n > 9))
