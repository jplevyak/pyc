# issues/219: a field read before it is assigned raises AttributeError, as
# in CPython, instead of reading a zero. Every object here is linked in the
# end, so each read is of a field the object has at some time.

class Node:
    def __init__(self, name):
        self.name = name

    def link(self, other):
        self.next = other
        self.count = 0


class Leaf:
    def __init__(self):
        self.next = None
        self.count = 7


def read_next(n):
    return n.next          # no handler here: the error leaves this function


def bump(n):
    n.count += 1           # reads before it writes
    return n.count


def gen(n):
    yield n.name
    yield n.next.name      # raises on the second step


a = Node("a")
b = Node("b")
try:
    print(read_next(a).name)
except AttributeError as e:
    print("AttributeError:", e)

a.link(b)                  # two-phase initialisation, used correctly
print(read_next(a).name, bump(a))

try:
    bump(b)
except AttributeError as e:
    print("AttributeError:", e)

# A receiver of either class: only Node may lack the field.
for x in [Leaf(), b, a]:
    try:
        print(type(x).__name__, x.count)
    except AttributeError as e:
        print("AttributeError:", e)

try:
    print(getattr(b, "next").name)
except AttributeError as e:
    print("AttributeError:", e)

g = gen(b)
print(next(g))
try:
    print(next(g))
except AttributeError as e:
    print("AttributeError:", e)

b.link(a)
print(bump(b), getattr(b, "next").name, [x.count for x in [Leaf(), b, a]])
g = gen(b)
print(next(g), next(g))
