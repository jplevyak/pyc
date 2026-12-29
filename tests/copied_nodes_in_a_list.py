# issues/276: the call passes originals and copies, and the analysis binds it
# to contours that overlap.
import copy


class Node:
    pass


class Constant(Node):
    def __init__(self, value):
        self.value = value


class Name(Node):
    def __init__(self, id):
        self.id = id


class Bin(Node):
    def __init__(self, left, right):
        self.left = left
        self.right = right


def show(n):
    if isinstance(n, Constant):
        v = n.value
        if isinstance(v, str):
            return "s" + v
        if isinstance(v, int):
            return "i" + str(v + 1)
        return "?"
    return "."


def leaf(i):
    if i == 0:
        return Constant(1)
    if i == 1:
        return Constant("a")
    if i == 2:
        return Constant(2.5)
    if i == 3:
        return Constant(None)
    return Name("x")


for b in [Bin(Constant(1), Constant("a")), Bin(Constant("b"), Name("y")), Bin(Name("x"), Constant(2))]:
    c = copy.deepcopy(b)
    print(show(c.left), show(c.right))


# copies stored back into the tree they came from, then copied again
def fix(n):
    if isinstance(n, Bin):
        n.left = copy.deepcopy(n.right)
        fix(n.left)
        fix(n.right)


t = Bin(leaf(0), leaf(1))
for i in range(5):
    t = Bin(t, Bin(leaf(i), leaf(4 - i)))
fix(t)
print(show(t.right), show(t.left))
for i in range(5):
    print(show(copy.deepcopy(Bin(leaf(i), leaf(4 - i))).left))
