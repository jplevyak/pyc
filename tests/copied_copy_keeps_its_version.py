# issues/226: a copy made from a mix of versions of a class kept the type tag and
# method slots of its source, so copying the copy ran code for the wrong version.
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
    r = N('z')
    for k in toks:
        if k.isdigit():
            n = C(int(k))
        elif k == 'u':
            n = U(r)
        elif k == 'n':
            n = C(None)
        else:
            n = N(k)
        r = B(n, r)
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


t = parse('q 7 u q 4'.split())
c = copy.deepcopy(t)
for i in range(2):
    c = copy.deepcopy(c)
if isinstance(c, B):
    c.left = copy.deepcopy(c.right)
for i in range(2):
    c = copy.deepcopy(c)
out = []
walk(t, out)
walk(c, out)
print(out)
