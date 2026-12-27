# issues/275
class Node:
    def __init__(self, kids): self.kids = kids
class Num(Node): pass
class Add(Node): pass
class Neg(Node): pass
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
        if (node, 0, 0) not in self.seen:
            Base.visit(self, node, *args)
    def visit_Num(self, node, func=None):
        self.out.append("num " + (func.name if func else "-"))
    def visit_Add(self, node, func=None):
        self.out.append("add " + (func.name if func else "-"))
        for c in node.kids: self.visit(c, func)
v = V()
t = Add([Num([]), Neg([Num([])]), Add([Num([])])])
for n in [t, Num([]), Neg([])]: v.visit(n)
for n in t.kids: v.visit(n, None)
v.visit(t, Fn("f"))
print(v.out)
