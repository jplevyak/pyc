# issues/226: as copied_nodes_of_mixed_values, with the values read.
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
    r = C(0)
    for k in toks:
        if k.isdigit():
            n = C(int(k))
        elif k == "u":
            n = U(r)
        elif k == "n":
            n = C(None)
        else:
            n = C(k)
        r = n if k == 'u' else B(r, n)
    return r


def rd(n):
    if isinstance(n, C):
        x = n.value
        if isinstance(x, str):
            return "s" + x
        if isinstance(x, int):
            return "i" + str(x + 1)
        return "?"
    if isinstance(n, N):
        return n.id
    return "."


def walk(n, out):
    out.append(rd(n))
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
