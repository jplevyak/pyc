# A method call on a value that is None or one of several lists (ifa/227).
# Codegen refused it: the merged list type the callee's `self` gets was
# compared by symbol with each member of the receiver's union.


def strings(n):
    if n == 0:
        return None
    if n == 1:
        return ["x"]
    return list("ab")


def floats(n):
    if n == 0:
        return None
    if n == 1:
        return [2.5]
    return [i * 0.5 for i in range(3)]


class A:
    def __repr__(self):
        return "A"


class B:
    def __repr__(self):
        return "B"


def objects(n):
    if n == 0:
        return None
    if n == 1:
        return [A()]
    return [B(), B()]


class Names:
    def __init__(self, n):
        self._n = None if n is None else list(n)

    @property
    def names(self):
        if self._n is None:
            self._n = ["x"]
        return self._n


for i in range(3):
    s = strings(i)
    f = floats(i)
    o = objects(i)
    print(s, str(f), repr(o), bool(s), f == None)
print(Names(None).names, Names(["a"]).names)
