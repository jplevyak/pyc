# issues/220 step 5: shedskin's VarLookup (python.py:560) and its two
# callers, lookup_var (python.py:554) and cpp.py:4436, as written there:
# an Optional[VarLookup] tested for truth, then its fields read.
from typing import NamedTuple, Optional


class Variable:
    def __init__(self, name):
        self.name = name


class Function:
    def __init__(self, parent):
        self.parent = parent
        self.vars = {}
        self.misses = set()


class ModuleVisitor:
    def __init__(self):
        self.globals = {}
        self.exc_names = {}


class VarLookup(NamedTuple):
    """Variable lookup result"""

    var: "Variable"
    is_global: bool


def smart_lookup_var(name: str, parent: Optional[Function], mv: ModuleVisitor, local: bool = False) -> Optional[VarLookup]:
    if parent and name in parent.vars:
        return VarLookup(parent.vars[name], False)
    elif not (parent and local):
        chain = []
        while isinstance(parent, Function):
            if name in parent.vars:
                for ancestor in chain:
                    ancestor.misses.add(name)
                return VarLookup(parent.vars[name], False)
            chain.append(parent)
            parent = parent.parent
        if name in mv.exc_names:
            return VarLookup(mv.exc_names[name], False)
        if name in mv.globals:
            return VarLookup(mv.globals[name], True)
    return None


def lookup_var(name: str, parent: Optional[Function], mv: ModuleVisitor, local: bool = False) -> Optional[Variable]:
    var = smart_lookup_var(name, parent, mv, local=local)
    if var:
        return var.var
    return None


def emit_name(name, func, mv, out):
    # cpp.py:4436
    var = smart_lookup_var(name, func, mv)
    if var:
        if var.is_global:
            out.append("mod::")
        out.append(var.var.name)
    else:
        out.append(name)


mv = ModuleVisitor()
mv.globals["g"] = Variable("g")
mv.exc_names["E"] = Variable("E")
outer = Function(None)
outer.vars["x"] = Variable("x")
inner = Function(outer)
inner.vars["y"] = Variable("y")

for n in ["y", "x", "g", "E", "nope"]:
    v = lookup_var(n, inner, mv)
    print(n, v.name if v else None, n in inner.misses)
    out = []
    emit_name(n, inner, mv, out)
    print("".join(out))
print(lookup_var("x", inner, mv, local=True))
r = smart_lookup_var("g", None, mv)
print(r.is_global, r.var.name, r[1], len(r), isinstance(r, tuple))
