# issues/275
class Node:
    def __init__(self, kids): self.kids = kids
class N0(Node): pass
class N1(Node): pass
class N2(Node): pass
class Fn:
    def __init__(self, name): self.name = name
class Base:
    def visit(self, node, *args):
        method = "visit_" + node.__class__.__name__
        visitor = getattr(self, method, None)
        if visitor:
            visitor(node, *args)
        else:
            self.generic_visit(node, *args)
    def generic_visit(self, node, *args):
        for c in node.kids: self.visit(c, *args)
class V(Base):
    def __init__(self):
        self.out = []
        self.seen = {}
    def visit(self, node, *args):
        if (node, 0) not in self.seen:
            Base.visit(self, node, *args)
    def visit_N0(self, node, func=None):
        self.out.append("N0 " + (func.name if func else "-"))
    def visit_N2(self, node, func=None):
        self.out.append("N2 " + (func.name if func else "-"))
        self.generic_visit(node, func)
v = V()
t0 = N1([N2([]), N2([])])
t1 = N2([N0([N1([]), N2([])])])
for n in [t0, N2([N1([]), N2([])]), N1([])]: v.visit(n, Fn("f"))
print(v.out)
