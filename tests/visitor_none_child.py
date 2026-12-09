# issues/225: a visitor whose `visit` builds its handler's name from the
# node's class, called as a METHOD on a child list that also may hold None.
# The computed name partitions `visit` by class, None included (its own
# name, visit_NoneType), so `self.visit(child)` chooses among the clones by
# `child`'s class: a null test for the None clone, then class tags. Two
# bugs: the class-tag dispatch refused a None clone, and DCE dropped
# `child` (no clone reads it) because it indexed the bound-method call
# `[closure, child]` by the callee's formal positions.
class Node:
    pass

class Name(Node):
    def __init__(self, id):
        self.id = id
    def _children(self):
        c = []
        return c

class Call(Node):
    def __init__(self, func, args):
        self.func = func
        self.args = args
    def _children(self):
        c = []
        c.append(self.func)
        for x in self.args:
            c.append(x)
        return c

class Dict(Node):
    def __init__(self, keys, values):
        self.keys = keys
        self.values = values
    def _children(self):
        c = []
        for k in self.keys:
            if k is not None:
                c.append(k)
        for v in self.values:
            c.append(v)
        return c

class Visitor:
    def visit(self, node):
        method = "visit_" + node.__class__.__name__
        visitor = getattr(self, method, None)
        if visitor:
            return visitor(node)
        return self.generic_visit(node)
    def generic_visit(self, node):
        for child in node._children():
            self.visit(child)

class Counter(Visitor):
    def __init__(self):
        self.names = 0
    def visit_Name(self, node):
        self.names += 1

def read_names(n):
    out = []
    for i in range(n):
        out.append("v" + str(i))
    return out

def read_ints(n):
    out = []
    for i in range(n):
        out.append(i)
    return out

keys = []
keys.append(None)
keys.append(Name("k"))
tree = Call(Name("f"), [Name("x"), Call(Name("g"), [Name("y")]), Dict(keys, [Name("v"), Name("w")])])
c = Counter()
c.visit(tree)
print(c.names, len(read_names(3)), sum(read_ints(4)))
