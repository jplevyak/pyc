# issues/226: two classes that hold each other, copied into themselves. Each
# copy got a new CreationSet, hence a new contour, until the pass limit.
import copy


class Node:
    pass


class C(Node):
    def __init__(self, value):
        self.value = value


class N(Node):
    def __init__(self, id):
        self.id = id


class B(Node):
    def __init__(self, left, right):
        self.left = left
        self.right = right


class U(Node):
    def __init__(self, x):
        self.x = x


def parse(toks):
    r = None
    for k in toks:
        if k.isdigit():
            n = C(int(k))
        elif k == "u":
            n = U(r)
        elif k == "n":
            n = C(1)
        else:
            n = C(0)
        r = n if r is None else B(r, n)
    return r


def walk(n, out):
    if isinstance(n, C):
        out.append('c')
    else:
        out.append('.')
    if isinstance(n, B):
        walk(n.left, out)
        walk(n.right, out)
    if isinstance(n, U):
        walk(n.x, out)


t = parse("7 q u n 3".split())
c = copy.deepcopy(t)
if isinstance(c, B):
    c.left = copy.deepcopy(c.right)
out = []
walk(t, out)
walk(c, out)
print(out)
