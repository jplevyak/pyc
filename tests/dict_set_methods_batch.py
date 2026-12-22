# issues/207: dict and set methods.
d = {1: "a", 2: "b", 3: "c"}
print(d.popitem(), d, 3 in d, len(d))
d[3] = "z"
d[4] = "y"
print(d.popitem(), d.popitem(), d)
print(d.pop(1), d.pop(9, "none"), d.pop(2, "none"), d)
try:
    d.popitem()
except KeyError as e:
    print(e)
try:
    d.pop(5)
except KeyError as e:
    print(e)

# popitem against hash collisions: every survivor stays reachable
m = {}
for i in range(200):
    m[i * 64] = i
for i in range(150):
    m.popitem()
print(len(m), all(i * 64 in m for i in range(50)), any(i * 64 in m for i in range(50, 200)))
m[64 * 77] = 5
print(m[64 * 77], m.popitem())

print(dict.fromkeys(["x", "y", "x"], 0), dict.fromkeys(range(3), "v"), dict.fromkeys("ab"))
a = {"x": 1, "y": 2}
b = {"y": 5, "z": 6}
print(a | b, b | a, a, b)
a |= b
print(a)

p = {1, 2}
q = {1, 2, 3}
print(p <= q, p < q, q <= p, p <= {1, 2}, p < {1, 2}, q >= p, q > p, p >= q)
print(p.issubset(q), p.issubset([1, 2, 5]), q.issuperset([3]), q.issuperset([4]), p.isdisjoint([7]), p.isdisjoint(q))
f = frozenset([1, 2])
print(f <= q, f.isdisjoint([3]), f.issubset(q), f < f)

l = [1, 2]
try:
    l.remove(5)
except ValueError as e:
    print(e)
l.remove(1)
print(l)
