# issues/277: copies of one class have several types, and each type takes its own
# version of the copying method. The call tells them apart by a tag for each type.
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
        elif k == 'u':
            n = U(r)
        elif k == 'n':
            n = C(None)
        else:
            n = C(k)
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


t = parse('u 3 u 3 k x q 4'.split())
c = copy.deepcopy(t)
for i in range(2):
    c = copy.deepcopy(c)
c = U(copy.deepcopy(c))
c = U(copy.deepcopy(c))
out = []
walk(t, out)
walk(c, out)
print(out)
