# issues/223: a call that chooses between clones of one function by an
# ARGUMENT's class, where every clone folded that formal to a constant.
# Each A holds a literal, so f's two contours no longer read `n`, and the
# dispatch tested a dead operand (C: `null`) and aborted.
class A:
    def __init__(self, v):
        self.value = v


def show(n):
    print(n.value)


def size(n):
    if isinstance(n.value, str):
        return len(n.value)
    return 0


for x in [A(1), A("s")]:
    show(x)
t = 0
for x in [A(1), A("st")]:
    t += size(x)
print(t)
