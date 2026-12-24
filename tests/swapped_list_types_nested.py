# ifa/231: what tells the instances apart may be further in. Tuples whose
# positions swap a str and a list, tuples of such tuples, and dict fields,
# whose contents sit in lists of their own.
def pairs(x, y):
    r = []
    r.append((x, y))
    return r


def nested(x, y):
    r = []
    r.append(((x, y), (y, x)))
    return r


class Tables:
    def __init__(self):
        self.fa = {}
        self.fb = {}

    def put(self, x, y):
        self.fa[len(self.fa)] = x
        self.fb[len(self.fb)] = y

    def rows(self):
        r = []
        for i in range(len(self.fa)):
            r.append((self.fa[i], self.fb[i]))
        return r


print(pairs("a", [7]), pairs([7], "a"))
print(nested("a", [7]), nested([7], "a"))

a = Tables()
a.put(1.5, [7])
b = Tables()
b.put([8, 9], 2.5)
print(a.fa, a.fb, b.fa, b.fb)
print(a.rows(), b.rows())
