# issues/224: isinstance against a tuple of classes was False for every
# value, literal or not. A literal tuple is lowered to one test per class
# (nested tuples flattened, as CPython does); a tuple held in a variable is
# tested by FA and codegen through its elements.
class A:
    pass


class B(A):
    pass


class C:
    pass


NUM = (int, float)
CLS = (C, (B, str))


def lit(x):
    return isinstance(x, (int, float))


def nested(x):
    return isinstance(x, (C, (B, str)))


def held(x):
    return isinstance(x, NUM)


def held_nested(x):
    return isinstance(x, CLS)


def a_or_none(x):
    return isinstance(x, (A, type(None)))


print(lit(1), lit(2.5), lit("s"))
print(nested(A()), nested(B()), nested(C()), nested("s"), nested(3))
print(held(1), held(2.5), held("s"))
for o in [A(), B(), C()]:
    print(held_nested(o))
for o in [A(), None]:
    print(a_or_none(o))
print(isinstance(1, ()), isinstance(1, (int,)))
