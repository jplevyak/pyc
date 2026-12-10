# issues/196: ast.unparse. CPython rebuilds the tree from pyc's ast.dump text
# and unparses it (pyc_lib/ast.py, scripts/gen_ast_module.py).
import ast

SRC = '''
def f(a, b=2, *args, c, d=..., **kw) -> int:
    """doc"""
    x = [i * 2 for i in range(10) if i % 3]
    y = {k: v for k, v in kw.items()}
    z = a if b else (lambda q: q + 1)(3)
    print(f"{x!r:>{b}} and {y}", 1e999, b"\\x00ab", "caf\\u00e9")
    return -a ** 2 + (b or c) * d[1:2, ::3]

class A(B, metaclass=M):
    @property
    def g(self):
        try:
            yield from h()
        except (KeyError, ValueError) as e:
            raise RuntimeError("bad") from e
        finally:
            del self.x
'''

tree = ast.parse(SRC)
print(ast.unparse(tree))
for node in ast.walk(tree):
    if isinstance(node, ast.Call):
        print("call:", ast.unparse(node))
    if isinstance(node, ast.BinOp):
        print("binop:", ast.unparse(node))
