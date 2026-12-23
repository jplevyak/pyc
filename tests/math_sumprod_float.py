# math.sumprod of floats is CPython's extended-precision sum (issues/207).
# The expected warning is right: an empty input sums to the int 0.
import math
import random

print(math.sumprod([0.1] * 10, [0.3] * 10), math.sumprod([1e16, 1.0, -1e16], [1.0, 1.0, 1.0]))
random.seed(11)
for k in range(40):
    n = 1 + k % 9
    d = [random.uniform(-1, 1) * 10.0 ** random.randrange(-12, 12) for _ in range(n)]
    w = [random.random() for _ in range(n)]
    print(math.sumprod(d, w))
