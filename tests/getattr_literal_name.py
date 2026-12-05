# issues/219: getattr(o, "name") with a literal name is the member read o.name,
# a bound method included and over a union of classes. A computed name, or a
# member no class has, is a compile error (as reading it would be).
import sys
class Node:
    def __init__(self, level):
        self.level = level
    def visit(self):
        return "visited %d" % self.level
class Other:
    def __init__(self):
        self.level = 7
n = Node(3)
print(getattr(n, "level"), getattr(n, 'visit')())
xs = [Node(1), Other()]
for x in xs:
    print(getattr(x, "level"))
