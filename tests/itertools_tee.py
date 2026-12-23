# itertools.tee (issues/207).
import itertools


def gen(n):
    for i in range(n):
        print("fetch", i)
        yield i * i


a, b = itertools.tee([1, 2, 3])
print(list(a), list(b))
# Each value is read from the input once, when the first iterator needs it.
a, b = itertools.tee(gen(4))
print(next(a), next(a))
print(next(b))
print(list(a))
print(list(b))
its = itertools.tee("abc", 3)
print(len(its), [list(i) for i in its])
print(len(itertools.tee([1], 0)))
# pairwise, the classic use.
a, b = itertools.tee(range(5))
next(b, None)
print(list(zip(a, b)))
# Long enough for the consumed prefix of a queue to be dropped.
a, b = itertools.tee(range(1000))
print(sum(a), sum(b))
try:
    itertools.tee([1], -1)
except ValueError as e:
    print("ValueError", e)
