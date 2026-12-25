# issues/247: a container that never gets an item has no element type, so a
# loop over it must be dead for the program to type. The loops of dict, set
# and list.sort now test for it, and tuple([]) has length 0.
print({})
print(dict({"b": 2}))
e = {}
print(e.copy(), list(e), sorted(e), e.keys(), e.values(), e.items(), e == dict({"c": 1}))
e.update(dict({"z": 1}))
print(e)


class E(dict):
    pass


print(E({"k": "v"}), E())

s = set(["a"])
t = set()
print(t, s, t | s, t - s, t & s, t == s, sorted(t), list(t))

print(sorted([]), sorted([], reverse=True), sorted([], key=len), sorted([3, 1, 2]))
x = []
x.sort()
print(x, tuple(x), set(x))


def upto(n):
    return tuple([i for i in range(n)])


print(upto(0), upto(3), len(upto(0)), len(upto(2)))
u = tuple([])
for y in u:
    print(y)
print(len(u), u, u + (1,), u == (), [z for z in u])
print(tuple(z for z in []), tuple({}), tuple(""), tuple(set()))
x.append(4)
print(len(tuple(x)), tuple(x))
