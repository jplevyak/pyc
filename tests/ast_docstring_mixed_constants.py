# issues/226: get_docstring over modules whose first statement is a Constant
# of different value types must give str or None, never the union of every
# Constant's value type. closed/224 splits Constant._docstring's receiver per
# Constant CreationSet, so its double read of `self.value` stays precise here.
import ast

srcs = ['"""Doc one."""\nx = 1\n', '42\n', '3.5\nprint(1)\n', 'b"raw"\n', '"""  Indented\n    doc."""\n', 'x = 1\n']
for s in srcs:
    d = ast.get_docstring(ast.parse(s))
    if d is None:
        print("none")
    else:
        print(d.upper(), len(d))

