# issues/226: deepcopy an ast tree, then test each node the walk yields.
# The untagged __deepcopy__ over the Constant clones reads its receiver out
# of a list element; the backtrack once walked on through that element and
# split append / __setitem__ / __pyc_bind__ per Constant every pass, and the
# analysis never converged. Constant copies made after __deepcopy__ was split
# per receiver now each get their own contour, so --strict accepts the call.
import ast
import copy

src = "x = 1\ny = x + 2.5\nz = [x, \"a\"]\n"
tree = ast.parse(src)
t2 = copy.deepcopy(tree)
n = 0
for node in ast.walk(t2):
    if isinstance(node, ast.Constant):
        n += 1
print(n)
