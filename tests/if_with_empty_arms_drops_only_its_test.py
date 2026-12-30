# issues/279: an `if` whose arms do nothing has its test dropped; the LLVM
# backend then ended the block in `unreachable`, so the code around it was
# optimized as if the outer test had failed ("other" for a Tree).
import sys


class Tree:
    def __init__(self, r):
        self.right = r


class Leaf:
    pass


class Bud:
    pass


def show(x):
    if isinstance(x, Tree):
        print("tree")
    else:
        print("other")


n = len(sys.argv)
x = Tree(Leaf() if n < 5 else Bud()) if n < 6 else Leaf()
if isinstance(x, Tree) and isinstance(x.right, Leaf):
    pass
show(x)
if isinstance(x, Tree):
    print("still a tree")


def pick(x, n):
    if isinstance(x, Tree) and (n > 2 or isinstance(x.right, Leaf)):
        pass
    elif n == 1:
        pass
    if isinstance(x, Tree):
        return "tree"
    return "other"


for i in range(4):
    t = Tree(Leaf() if i > 1 else Bud()) if i > 0 else Leaf()
    print(i, pick(t, i))
