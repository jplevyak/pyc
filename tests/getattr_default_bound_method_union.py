# ifa/220: getattr with a None default over two receiver classes leaves a
# {None, bound method} value; calling it after the truth test must dispatch
# on the bound object's class.
class ConstVisitor:
    def visit_Module(self, node):
        print("const module", node)


class GenerateVisitor:
    def visit_Module(self, node):
        print("gen module", node)


for v in [ConstVisitor(), GenerateVisitor()]:
    m = getattr(v, "visit_Module", None)
    if m:
        m(1)
