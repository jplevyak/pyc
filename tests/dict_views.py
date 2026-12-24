# issues/240: keys(), values() and items() are live views, not iterators.
from collections import Counter, defaultdict

d = {1: "a", 2: "b"}
k = d.keys()
v = d.values()
it = d.items()
print(k, v, it)
print(list(k), list(k), len(k), len(v), len(it))
d[3] = "c"
print([x for x in k], [x for x in v], [x for x in it])
del d[1]
print(k, 1 in k, 2 in k, "b" in v, "zz" in v, (2, "b") in it, (2, "c") in it, (9, "b") in it)
print(sorted(k), max(k), min(v), sum(k), list(reversed(k)), list(reversed(it)))
print(list(zip(k, v)), list(enumerate(v)), ",".join(v), tuple(k), [x * 2 for x in k])
print(str(k), repr(v), "%s" % it, f"{k}")
print(bool(k), bool({}.keys()))
for a in k:
    for b in k:
        print(a, b, end=";")
print()

# keys and items are sets to the operators
e = {2: "b", 5: "e"}
print(sorted(k & e.keys()), sorted(k | e.keys()), sorted(k - e.keys()), sorted(k ^ e.keys()))
print(sorted(k & [3, 9]), sorted(k | {7}), sorted({2, 9} & k), sorted({2, 9} - k), sorted({9} | k))
print(k == {2, 3}, {2, 3} == k, k != e.keys(), k <= {2, 3, 4}, k < {2, 3}, k >= {2}, k > {2, 3}, {2} < k)
print(it & e.items(), sorted(it - e.items()), it == {2: "b", 3: "c"}.items(), k.isdisjoint([7]), k.isdisjoint(e))

# different key and value types at once
s = {"x": 1.5, "y": 2.5}
print(s.keys(), s.values(), s.items(), sorted(s.values()))
n = {"p": [1], "q": [2, 3]}
for key, val in n.items():
    val.append(0)
    print(key, val)
print(n.values())

c = Counter("abca")
ck = c.keys()
c["z"] += 1
print(ck, sorted(c.items()))
g = defaultdict(list)
gv = g.values()
g["m"].append(4)
print(gv, len(gv))


class Lower(dict):
    def __contains__(self, key):
        return key.lower() in self.keys()


w = Lower()
w["ab"] = 1
print("AB" in w, "AB" in w.keys(), w.keys())


def first(view):
    for x in view:
        return x
    return -1


print(first(k), first({7: 0}.keys()), first(range(4, 6)))
d.clear()
print(list(k), len(it), k)
