# issues/196: a generator expression is lazy, as CPython's: a hidden generator
# function on the first iterable (python_parse.cc's rewrite_genexprs).
import sys

paths = ["/usr/lib", "/home/u"]
filename = "/home/u/x.py"
print(next(path for path in paths if filename.startswith(path)))
print(next((x for x in [1, 2] if x > 5), -1))

# laziness: the consumer stops early
seen = []
def probe(x):
    seen.append(x)
    return x > 2
print(any(probe(x) for x in range(10)), seen)

# the first iterable is evaluated at creation, the rest lazily
g = (x * 10 for x in [1, 2, 3])
print(next(g), next(g), list(g))

def scale(k, xs):
    return sum(x * k for x in xs if x % 2)
print(scale(3, range(10)))

class C:
    vals = [3, 1, 2]
    total = sum(v for v in vals)
print(C.total)

print(sorted(w.upper() for w in "b a c".split()))
print(",".join(str(i) for i in range(4)))
print(max(len(s) for s in ["ab", "abcd", "c"]))
print(dict((k, k * k) for k in range(3)))
print(tuple(i for i in range(3)))
print(set(c for c in "abca") == {"a", "b", "c"})
print([sum(x * y for x in range(3)) for y in range(4)])
print(list((a, b) for a in range(3) for b in range(a) if a + b > 1))
print(list(x for x in (y * 2 for y in range(4)) if x))
print(min((t for t in [(2, "b"), (1, "z")]), key=lambda t: t[1]))
it = (i for i in range(2))
for i in it:
    print("loop", i)
try:
    next(it)
except StopIteration:
    print("StopIteration")
