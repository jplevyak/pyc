# issues/226: nodes with an int, a str and a None value, copied through one
# `__deepcopy__` contour. The copy had the mix of all three, and nothing
# sent that demand to the `self` they met in.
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
            n = C(None)
        else:
            n = C(k)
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


t = parse("7 u 3".split())
c = copy.deepcopy(t)
if isinstance(c, B):
    c.left = copy.deepcopy(c.right)
out = []
walk(t, out)
walk(c, out)
print(out)
