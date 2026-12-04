# issues/175: d[k] on a missing key raises KeyError, and the handler around
# the subscript takes it: a load, a function boundary, an augmented
# assignment (the try/except counting idiom), an int key, an empty dict.
d = {"a": 1, "b": 2}
try:
    print(d["c"])
except KeyError as e:
    print("KeyError", e)

def get(m, k):
    return m[k]

try:
    print(get(d, "a"))
    print(get(d, "z"))
except KeyError as e:
    print("caught", e)

counts = {}
for w in "a b a c a".split():
    try:
        counts[w] += 1
    except KeyError:
        counts[w] = 1
print(sorted(counts.items()))

n = {1: "x"}
try:
    v = n[2]
    print("no", v)
except KeyError as e:
    print("int key", e)
print(n[1])
emp = {}
try:
    print(emp["q"])
except KeyError as x:
    print("empty", x)
print("end")
