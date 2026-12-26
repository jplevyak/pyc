# issues/256: instances cached by argument, and a count kept through cls.
class Key:
    cache = {}
    def __new__(cls, name):
        if name in Key.cache:
            return Key.cache[name]
        o = super(Key, cls).__new__(cls)
        Key.cache[name] = o
        o.name = name
        return o
print(Key("a") is Key("a"), Key("a") is Key("b"), Key("b").name)
def make(c, n):
    return c(n)
print(make(Key, "z").name)
class Node:
    created = 0
    def __new__(cls):
        cls.created += 1
        return super().__new__(cls)
class Leaf(Node):
    pass
n = Node()
l = Leaf()
m = Leaf()
print(Node.created, Leaf.created, n.created, l.created)
