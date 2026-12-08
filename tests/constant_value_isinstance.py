# issues/224: shedskin's reads of ast.Constant.value. One class whose field
# holds a different type per object, read through a base-class list and
# tested with isinstance, as shedskin's ast_utils.is_str / is_num do.
class AST:
    pass


class Constant(AST):
    def __init__(self, value):
        self.value = value


class Name(AST):
    def __init__(self, id):
        self.id = id


def is_str(node):
    return isinstance(node, Constant) and isinstance(node.value, str)


def is_num(node):
    return isinstance(node, Constant) and isinstance(node.value, (int, float))


def is_none(node):
    return isinstance(node, Constant) and node.value is None


def describe(node):
    if is_str(node):
        return "str " + node.value
    if is_num(node):
        return "num " + str(node.value * 2)
    if is_none(node):
        return "none"
    if isinstance(node, Name):
        return "name " + node.id
    return "other"


nodes = [Constant(1), Constant("s"), Constant(2.5), Name("x"), Constant(None), Constant(b"b")]
for n in nodes:
    print(describe(n))
