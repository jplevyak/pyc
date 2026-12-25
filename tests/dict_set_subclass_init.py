# issues/242: subclasses of dict, set and frozenset. The storage exists
# before __init__ runs, as in CPython, so a subclass's own __init__ need not
# call the base's; the constructor takes a source; and set's and frozenset's
# text names the class.
class D(dict):
    pass


d = D({"q": 2})
d["z"] = 5
print(d, len(d), isinstance(d, dict), d == {"q": 2, "z": 5})
p = D([("a", 1), ("b", 2)])
print(p, sorted(p), p["b"], dict(p))


class E(dict):
    pass


# Another class's keys and values are not D's.
print(E({1: "b"}))


# dict's constructor does not go through a subclass's __setitem__.
class Loud(dict):
    def __setitem__(self, k, v):
        print("set", k)
        dict.__setitem__(self, k, v)


n = Loud({"q": 2})
n["z"] = 5
print(n)


class NoBase(dict):
    def __init__(self, tag):
        self.tag = tag


b = NoBase("t")
b["a"] = 1
print(b, b.tag, len(b))


# The base's constructor adds to what is there.
class First(dict):
    def __init__(self, xs):
        self["first"] = 0
        super().__init__(xs)
        self.n = len(self)


f = First({"b": 1, "first": 7})
print(f, f.n)


class S(set):
    def total(self):
        return sum(self)


s = S([1, 2, 2])
s.add(4)
print(s, s.total(), 2 in s, S(), s == {1, 2, 4}, {1})


class Tagged(set):
    def __init__(self, tag):
        self.tag = tag


t = Tagged("x")
t.add(3)
print(t, t.tag)


class Pair(set):
    def __init__(self, a, b):
        super().__init__([a, b])
        self.first = a


r = Pair(5, 6)
print(r, r.first, r - {5})


class Quiet(set):
    def __repr__(self):
        return "<%d>" % len(self)


class Quieter(Quiet):
    pass


print(Quiet([1]), str(Quieter([1, 2])), [Quieter([3])])


class F(frozenset):
    def size(self):
        return len(self)


z = F([1, 2])
print(z, z.size(), F(), z | {3}, frozenset([1]), {z: 1})


# A base listed before dict or set: object still comes last.
class Mixin:
    def hi(self):
        return "hi"


class MD(Mixin, dict):
    pass


class MS(Mixin, set):
    def __init__(self):
        self.k = 1


md = MD([("a", 1)])
ms = MS()
ms.add(2)
print(md, md.hi(), md == {"a": 1}, ms, ms.hi(), ms.k)
