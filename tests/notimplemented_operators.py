class V:
    def __init__(self, n):
        self.n = n

    def __add__(self, o):
        if isinstance(o, V):
            return V(self.n + o.n)
        if isinstance(o, int):
            return V(self.n + o)
        return NotImplemented

    def __radd__(self, o):
        return self.__add__(o)

    def __eq__(self, o):
        if isinstance(o, V):
            return self.n == o.n
        return NotImplemented

    def __lt__(self, o):
        if not isinstance(o, V):
            return NotImplemented
        return self.n < o.n

    def __repr__(self):
        return "V(" + str(self.n) + ")"


v = V(3)
print(v + V(4), v + 1, 1 + v)
print(v == V(3), v != V(3), v == 3, v != 3, v == "x", v == None, V(1) in [V(2), V(1)])
print(v < V(4), v > V(4), sorted([V(3), V(1)]))


def error(f):
    try:
        print(f())
    except TypeError as e:
        print("TypeError", e)


error(lambda: v + "s")
error(lambda: "s" + v)
error(lambda: v + None)
error(lambda: v < 3)
error(lambda: v > 3)
error(lambda: v + 2.5)
v += 5
print(v)
