# issues/226: copies of copies, substituted back into the tree. The
# context-matched walk asked which objects one variable can hold under every
# call context of the recursive readers, and the compiler did not finish.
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


def leaves(n, out):
    if isinstance(n, B):
        leaves(n.left, out)
        leaves(n.right, out)
    else:
        out.append(n)
    return out


t = B(C(7), B(C("q"), B(C(1.5), N("k"))))
u = copy.deepcopy(t)
for q in leaves(t, []) + leaves(u, []):
    r = copy.deepcopy(q)
    print(rd(q), rd(r))
w = copy.deepcopy(B(u, t))
print([rd(x) for x in leaves(w, [])])


def subst(n):
    if isinstance(n, B):
        n.left = subst(n.left)
        n.right = subst(n.right)
        return n
    if isinstance(n, C):
        return copy.deepcopy(n)
    return n


w = subst(copy.deepcopy(w))
print([rd(x) for x in leaves(w, [])])
