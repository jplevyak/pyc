# issues/242: dict(a=1) dropped its keywords and made an empty dict; a
# subclass of dict takes them too.
print(dict(z=3), len(dict(a=1, b=2)))
print(dict({"a": 1}, z=3, a=9), dict([("k", 1)], j=2))


class D(dict):
    pass


print(D(z=3), D({"q": 2}, z=3), D([("m", 4)]))
d = D()
d["m"] = 1
print(d, len(D()))


class Named(dict):
    def __init__(self, n):
        super().__init__(x=n, xs=2)
        self.n = n


f = Named(1)
print(f, f.n)
