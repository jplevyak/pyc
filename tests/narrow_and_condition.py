# `while isinstance(x, A) and p:` narrows x in the body (issues/226): each
# operand of a test branches on its own; merged into one bool, the body saw
# every class x can hold, and node.value read C's int.
class N: pass
class A(N):
    def __init__(self, v, c): self.value = v; self.ctx = c
class C(N):
    def __init__(self, v): self.value = v
class M(N):
    def __init__(self, i): self.id = i
def look(node):
    while isinstance(node, A) and isinstance(node.ctx, M):
        node = node.value
    if isinstance(node, M):
        return node.id
    return "-"
for n in [A(A(M("x"), M("l")), M("l")), C(1), M("y"), A(C(2), M("l"))]:
    print(look(n))
xs = [A(A(M("x"), M("l")), M("l")), C(1), M("y"), A(C(2), M("l"))]
print(len([n.value for n in xs if isinstance(n, A) and isinstance(n.value, M)]))
print([n.ctx.id for n in xs if not (not isinstance(n, A) or not isinstance(n.ctx, M))])
for n in xs:
    w = n.value if isinstance(n, A) and isinstance(n.value, M) else None
    print("-" if w is None else w.id)
