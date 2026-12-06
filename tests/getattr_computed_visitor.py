# issues/219: getattr/hasattr with a COMPUTED name. The visitor builds the
# method name from the node's class name; the analysis splits `visit` by node
# class so each contour knows its name, and a call passing a union of node
# classes chooses the clone by the argument's class tag.
class Name:
    def __init__(self, id):
        self.id = id


class Num:
    def __init__(self, n):
        self.n = n


class BinOp:
    def __init__(self, left, op, right):
        self.left = left
        self.op = op
        self.right = right


class Printer:
    def __init__(self):
        self.out = []

    def visit(self, node):
        method = "visit_" + node.__class__.__name__
        visitor = getattr(self, method, None)
        if visitor:
            visitor(node)
        else:
            self.generic_visit(node)

    def generic_visit(self, node):
        self.out.append("?")

    def visit_Name(self, node):
        self.out.append(node.id)

    def visit_BinOp(self, node):
        self.out.append("(")
        self.visit(node.left)
        self.out.append(node.op)
        self.visit(node.right)
        self.out.append(")")


import sys


def build(k):
    if k == 0:
        return Name("v")
    if k % 3 == 0:
        return Num(k)
    return BinOp(build(k - 1), "+-*"[k % 3], build(k - 2 if k > 1 else 0))


p = Printer()
for node in [Name("a"), Num(1), BinOp(Name("b"), "*", Num(3)), build(len(sys.argv) + 4)]:
    p.visit(node)
    p.out.append(";")
print(" ".join(p.out))
print(hasattr(p, "visit_" + "Name"), hasattr(p, "visit_Num"))

field = "id"
print(getattr(Name("q"), field, "-"), getattr(Num(4), field, "-"))
kinds = []
for node in [Name("a"), Num(1), BinOp(Num(1), "+", Num(2))]:
    kinds.append(node.__class__.__name__)
print(kinds)
