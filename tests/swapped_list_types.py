# ifa/231: two instances of one class whose fields hold the same types swapped,
# (int, str) and (str, int). The types alone do not tell the instances apart;
# which field holds which does.
class Pair:
    def __init__(self):
        self.ks = []
        self.vs = []

    def put(self, k, v):
        self.ks.append(k)
        self.vs.append(v)

    def first(self):
        return self.ks[0]

    def rows(self):
        r = []
        for i in range(len(self.ks)):
            r.append((self.ks[i], self.vs[i]))
        return r


a = Pair()
a.put(1, "a")
b = Pair()
b.put("b", 1)
print(a.first() + 1, b.first() + "!")
print(a.rows(), b.rows())
print(a.ks, a.vs, b.ks, b.vs)
