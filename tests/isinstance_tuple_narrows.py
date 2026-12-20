# issues/226: isinstance against a tuple of classes narrows the operand on
# both sides, and a side nothing reaches is not analysed (first's raise for
# M and F), while one something does reach still runs (L, K).
class N:
    pass
class M(N):
    def __init__(self, body): self.body = body
class F(N):
    def __init__(self, body): self.body = body
class L(N):
    def __init__(self, body): self.body = body
class K(N):
    def __init__(self): self.x = 1


def first(node):
    if not isinstance(node, (M, F)):
        raise TypeError("no body list")
    return len(node.body)


def kind(node):
    if isinstance(node, (M, F)):
        return "list"
    return "other"


for node in [M([K()]), F([K(), K()]), L(K()), K()]:
    print(kind(node))
    try:
        print(first(node))
    except TypeError as e:
        print("TypeError", e)
