# issues/226: a Constant's value read over everything ast.walk yields. The
# demand splits kind's formal per Constant CreationSet; the other node
# classes stay together.
import ast

def kind(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return "s"
        if isinstance(node.value, (int, float)):
            return "n"
    return ""

tree = ast.parse("x = 'a'\ny = 1.5\nz = f(2, 'b')\n")
for node in ast.walk(tree):
    k = kind(node)
    if k:
        print(k)
