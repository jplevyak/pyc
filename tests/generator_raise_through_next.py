# A generator body's exception reaches the caller of the builtin next(), not
# a StopIteration in its place: next() asks __pyc_more__ first, and its test
# for the body's pending exception must not be folded away (the resume is a
# runtime call, with no call edge to the body).
class Boom(Exception):
    pass


def gen(x):
    yield x
    if x > 0:
        raise Boom("raised in the body")
    yield x + 1


g = gen(3)
print(next(g))
try:
    print(next(g))
except Boom as e:
    print("Boom", e)

h = gen(0)
print(next(h), next(h))
try:
    next(h)
except StopIteration:
    print("StopIteration")
