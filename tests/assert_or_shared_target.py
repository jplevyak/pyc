# An `or` of isinstance tests that folds to one arm in a contour: the C
# writer jumps to the shared target it already wrote (issues/226).
class N: pass
class A(N):
    def __init__(self, v, c): self.value = v; self.ctx = c
class C(N):
    def __init__(self, v): self.value = v
class M(N):
    def __init__(self, i): self.id = i
def look(node):
    assert isinstance(node, A) or isinstance(node, M) or isinstance(node, C)
    if isinstance(node, C):
        return "-"
    if isinstance(node, M):
        return node.id
    assert isinstance(node, A)
    v = node.value
    return "v" if isinstance(v, M) else "w"
for n in [A(A(M("x"), M("l")), M("l")), C(1), M("y"), A(C(2), M("l"))]:
    print(look(n))
