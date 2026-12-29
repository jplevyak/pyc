# issues/276: a call whose argument is one of several versions of ONE class (a
# Constant holding an int, one holding a str, and their copies) picks the
# version of the callee by the object's concrete type.
import copy


class Node:
    pass


class Constant(Node):
    def __init__(self, value):
        self.value = value


class Name(Node):
    def __init__(self, id):
        self.id = id


class Un(Node):
    def __init__(self, operand):
        self.operand = operand


class Bin(Node):
    def __init__(self, left, right):
        self.left = left
        self.right = right


def show(n):
    if isinstance(n, Constant):
        v = n.value
        if isinstance(v, str):
            return "s" + v
        if isinstance(v, int):
            return "i" + str(v + 1)
        return "?"
    if isinstance(n, Name):
        return n.id
    if isinstance(n, Un):
        return "-" + show(n.operand)
    if isinstance(n, Bin):
        return "(" + show(n.left) + " " + show(n.right) + ")"
    return ""


def dup(n):  # deepcopy by hand
    if isinstance(n, Constant):
        return Constant(n.value)
    if isinstance(n, Un):
        return Un(dup(n.operand))
    if isinstance(n, Bin):
        return Bin(dup(n.left), dup(n.right))
    if isinstance(n, Name):
        return Name(n.id)
    return n


t = Bin(Constant(1), Bin(Constant("a"), Un(Name("x"))))
print(show(t), show(copy.deepcopy(t)), show(dup(t)))
