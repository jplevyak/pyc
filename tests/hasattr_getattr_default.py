# issues/219: hasattr(o, "f") and getattr(o, "f", default) with a literal name:
# a field set after construction, methods and class attributes, a union of
# classes some of which lack the field (and None), narrowing in the branch
# hasattr decides, class values, and builtin receivers.
class Node:
    kind = "node"

    def __init__(self, name):
        self.name = name

    def link(self, other):
        self.next = other

    def describe(self):
        return "Node " + self.name


class Leaf:
    def __init__(self, value):
        self.value = value
        self.lineno = 7


a = Node("a")
b = Node("b")
print(hasattr(a, "next"), hasattr(a, "name"), hasattr(a, "describe"), hasattr(a, "kind"), hasattr(a, "nope"))
print(getattr(a, "next", None) is None)
a.link(b)
print(hasattr(a, "next"), hasattr(b, "next"), getattr(a, "next", None) is b)
print(getattr(a, "next", a).name, getattr(b, "next", a).name)

x = Node("x")
x.link(x)
items = [x, Leaf(3), None, Leaf(4)]
for it in items:
    print(hasattr(it, "lineno"), getattr(it, "lineno", -1), hasattr(it, "next"))
    if hasattr(it, "value"):
        print("value", it.value)

print(hasattr(Node, "describe"), hasattr(Node, "kind"), hasattr(Leaf, "kind"))

print(hasattr([1], "append"), hasattr("s", "upper"), hasattr(3, "nope"), hasattr(None, "x"))
