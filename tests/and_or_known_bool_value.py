# issues/226: `isinstance(n, C) and <False>` is False, not bool, where the
# first test is undecided: the value that ends an `and` at a bool operand is
# False (True for `or`). So `tag`'s first branch is dead for Name/Constant(None)
# and `n.value` is never read there.
class AST:
    pass


class Constant(AST):
    def __init__(self, value):
        self.value = value


class Name(AST):
    def __init__(self, id):
        self.id = id


def is_str(n):
    return isinstance(n, Constant) and isinstance(n.value, str)


def not_const_or_none(n):
    return not isinstance(n, Constant) or n.value is None


def tag(n):
    if is_str(n):
        return "str " + n.value
    if not_const_or_none(n):
        return "other"
    return "value"


for n in [Name("x"), Constant(None)]:
    print(tag(n), is_str(n), not_const_or_none(n))
a, b = 3, 0
print(a and b, b or a, (a is None) and b, (a is not None) or b, (a is None) or b, (a is not None) and a)
