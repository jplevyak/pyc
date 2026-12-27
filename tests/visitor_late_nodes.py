# issues/275
class Node:
    def __init__(self, kids): self.kids = kids
class N0(Node): pass
class N1(Node): pass
class N2(Node): pass
class N3(Node): pass
class N4(Node): pass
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
    def visit_N0(self, node, func):
        self.out.append("N0 " + (func.name if func else "-"))
        self.seen[(node, 1)] = func
        for c in node.kids: self.visit(c, func or Fn("N0"))
    def visit_N1(self, node, func):
        self.out.append("N1 " + (func.name if func else "-"))
        self.generic_visit(node, func)
    def visit_N2(self, node, func):
        self.out.append("N2 " + (func.name if func else "-"))
        self.generic_visit(node, func)
    def visit_N3(self, node, func):
        self.out.append("N3 " + (func.name if func else "-"))
        self.generic_visit(node, func)
    def visit_N4(self, node, func):
        self.out.append("N4 " + (func.name if func else "-"))
        self.seen[(node, 1)] = func
        for c in node.kids: self.visit(c, func or Fn("N4"))
v = V()
t0 = N0([N0([N4([N4([]), N0([])]), N0([N1([])]), N3([N2([])])])])
for n in t0.kids: v.visit(n, None)
for n in [t0, N0([]), N3([])]: v.visit(n, None)
v.visit(t0, None)
print(v.out)
