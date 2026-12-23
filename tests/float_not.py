# `not x` of a float: float.__not__ used an int-only primitive, and this did
# not compile.
import sys


def zero(x):
    if not x:
        return "zero"
    return "nonzero"


n = float(len(sys.argv))
print(zero(n), zero(n - n), zero(-0.0), zero(float("nan")), zero(1e-300))
print(not n, not 0.0, not (n - n), not not n, not 5, not 0)
while not n > 3.0:
    n += 1.0
print(n, not n and True)
