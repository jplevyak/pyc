# pyc targets CPython 3.12 (test_pyc.py TARGET_PYTHON). Source using later
# syntax -- here a type-parameter default, PEP 696, Python 3.13 -- is a
# SyntaxError at its line from pyc's ast.parse whatever python3 the machine
# has: CPython 3.12 cannot parse it, and on a newer CPython pyc's dumper
# refuses a field its 3.12 classes do not have (scripts/gen_ast_module.py).
import ast

try:
    ast.parse("x = 1\ntype Alias[T = int] = list[T]\n")
    print("parsed")
except SyntaxError as e:
    print(type(e).__name__, e.lineno)
print(type(ast.parse("y = [i for i in range(3)]\n").body[0]).__name__)
