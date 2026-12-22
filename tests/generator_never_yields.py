# issues/226: a generator whose every yield is dead, because it loops over a
# list nothing is ever added to. shedskin's
#   any(name in vars for vars in mv.current_with_vars if vars)
# is the shape. The consumer's loop must be dead too, not refused for reading
# a value that has no type.
class MV:
    def __init__(self):
        self.with_vars: list[list[str]] = []


def lookup(name, mv):
    if any(name in vars for vars in mv.with_vars if vars):
        return 1
    return 2


def g(xs):
    for x in xs:
        yield x


def fails(xs):
    for x in xs:
        yield x
    raise ValueError("v")


def delegate(xs):
    r = yield from returns(xs)
    print("r", r)
    yield from g(xs)


def returns(xs):
    for x in xs:
        yield x
    return 7


empty: list[int] = []
print(lookup("a", MV()))
for y in g(empty):
    print(y)
print(list(g(empty)), sum(g(empty)), any(g(empty)), all(g(empty)), 3 in g(empty))
print(next(g(empty), None))
try:
    next(g(empty))
    print("bad")
except StopIteration:
    print("stop")
try:
    for y in fails(empty):
        print(y)
except ValueError as e:
    print("ve", e)
try:
    next(fails(empty))
except ValueError as e:
    print("ve", e)
for y in delegate(empty):
    print(y)
# The same generators where they do yield.
print([y for y in g([1, 2])])
for s in g(["a"]):
    print(s)
for y in delegate([1, 2]):
    print(y)
