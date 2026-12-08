# issues/196 Step 2: pyc_lib/ast.py, generated from CPython's ast module.
# ast.parse runs CPython on the source and reads its tree back into typed
# node classes; dump, walk, iter_child_nodes, get_docstring and NodeVisitor
# are pyc code. Every line printed here must match CPython.
import ast

SRC = '''"""Module doc.

    Indented second paragraph.
"""
import os
from . import sibling as sib


class Point(object):
    """A point."""

    def __init__(self, x=1, y=2.5):
        self.x = x
        self.y = y


def f(a, *args, b=None, **kw):
    """Tabs\tand "quotes" and 'apostrophes' and é."""
    s = "line one\\nline two\\\\ back"
    data = b"\\x00\\xff ab"
    empty = b""
    big = 9223372036854775807
    neg = -3
    flags = (True, False, None, ...)
    if a > 0 and not b:
        return [i * 2 for i in range(a) if i % 3]
    elif a is None:
        pass
    while True:
        break
    try:
        x = {k: v for k, v in kw.items()}
    except (KeyError, ValueError) as e:
        raise
    finally:
        del s
    return lambda q: q + 1
'''


# A Constant's value has a different type per node. Through a formal
# holding only Constants, pyc splits this function per Constant
# CreationSet (closed/224). Over every node `ast.walk` yields it cannot yet
# (issues/225).
def kind(node):
    if isinstance(node.value, str):
        return "str"
    if isinstance(node.value, bytes):
        return "bytes"
    if node.value is None:
        return "None"
    return ""


def main():
    tree = ast.parse(SRC)
    print(ast.dump(tree))
    print(ast.get_docstring(tree))
    print(ast.get_docstring(tree.body[3]))
    print(ast.get_docstring(tree.body[4]))
    print(ast.get_docstring(tree.body[4], clean=False))
    print(ast.get_docstring(tree.body[3].body[1]))
    print(len(list(ast.walk(tree))))
    consts = [node for node in ast.walk(tree) if isinstance(node, ast.Constant)]
    print([k for k in [kind(node) for node in consts] if k])
    print(len(list(ast.iter_child_nodes(tree.body[4]))))
    fn = tree.body[4]
    print(fn.name, fn.lineno, fn.col_offset, fn.end_lineno, len(fn.body))
    made = ast.Call(ast.Attribute(ast.Name("obj", ast.Load()), "method", ast.Load()),
                    [ast.Constant(1), ast.Constant("two")], [])
    print(ast.dump(made))
    ret = ast.Return(ast.Name("None", ast.Load(), lineno=7))
    print(ast.dump(ret), ret.value.lineno)
    print(ast.dump(ast.ImportFrom("builtin", [ast.alias("*", None)], 0)))
    print(ast.dump(ast.parse("x = 1\n").body[0]))
    try:
        ast.parse("x = = 1\n")
    except SyntaxError as e:
        print("SyntaxError", str(e))


main()
