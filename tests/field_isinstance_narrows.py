# issues/226: isinstance on a field narrows the next read of it. `value` holds a
# number in one class and a node in another, so without that `show` got both.
import copy
class Expr:
    pass
class Name(Expr):
    def __init__(self, id):
        self.id = id
class Attr(Expr):
    def __init__(self, value, attr):
        self.value = value
        self.attr = attr
class Num(Expr):
    def __init__(self, value):
        self.value = value
class Aug:
    def __init__(self, target):
        self.target = target
def show(e):
    if isinstance(e, Name):
        return e.id
    return "?"
def direct(node):
    if isinstance(node.target, Name):
        return node.target.id
    elif isinstance(node.target, Attr):
        return show(node.target.value) + "." + node.target.attr
    return "-"
for a in [Aug(Name("x")), Aug(Attr(Name("y"), "z")), Aug(Num(3))]:
    print(direct(a))
def copied(node):
    clone = copy.deepcopy(node)
    assert isinstance(clone, Aug)
    if isinstance(clone.target, Name):
        b = node.target
        l = Name(clone.target.id)
        return l.id
    elif isinstance(clone.target, Attr):
        c = node.target
        l2 = Attr(clone.target.value, clone.target.attr)
        return show(l2.value) + "." + l2.attr
    return "-"

def asserted(node):
    assert isinstance(node.target, Attr)
    print("checked", show(node.target))          # a call: `target` is only set in __init__
    return show(node.target.value)
def early(node):
    if not isinstance(node.target, Attr):
        return "?"
    return show(node.target.value)
def both(node):
    return isinstance(node.target, Attr) and isinstance(node.target.value, Name) and node.target.value.id == "y"
def deep(node):
    if isinstance(node, Aug) and isinstance(node.target, Attr) and isinstance(node.target.value, Name):
        return node.target.value.id + node.target.attr
    return "?"
print(asserted(Aug(Attr(Name("y"), "z"))))
for a in [Aug(Name("x")), Aug(Attr(Name("y"), "z")), Aug(Num(3))]:
    print(early(a), both(a), deep(a), copied(a))
