# issues/226: Constant copies made after __deepcopy__ was split per receiver
# need a contour each; --strict refused the call or the program did not type.
import ast, copy
tree = ast.parse("def f(x):\n    y = [i * 2 for i in x if i]\n"
                 "    return (y, 'a', 1.5, None, b'z', ...)\n")
c = copy.deepcopy(tree.body[0])
print(type(c).__name__, len(c.body))
print(ast.dump(tree.body[0]) == ast.dump(c))
t2 = copy.deepcopy(tree)
print(len(t2.body))
