# issues/173 item 1: a parameter or a loop variable named as a class is not the class (block).
class node:
    def __init__(self, v):
        self.leaf = 0
        self.v = v
def mark(node):
    node.leaf = 1
def pick(xs):
    for node in xs:
        node.leaf += 5
f = lambda node: node.leaf
a, b = node(1), node(2)
mark(a)
pick([a, b])
print(a.leaf, b.leaf, f(a))
