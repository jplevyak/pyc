# issues/226: ast.get_docstring over ast.walk, behind an isinstance against a
# tuple of classes (shedskin's docstring path).
import ast

src = '"""Mod doc."""\nx = 1\ny = 2.5\nz = b"q"\nw = None\ndef f():\n    """F doc."""\n    return ...\nclass C:\n    """C doc."""\n    t = True\n'
tree = ast.parse(src)
for node in ast.walk(tree):
    if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)):
        d = ast.get_docstring(node)
        print(type(node).__name__, d)
