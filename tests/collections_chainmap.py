# collections.ChainMap (issues/207).
from collections import ChainMap, defaultdict

defaults = {"color": "red", "user": "guest"}
env = {"user": "admin"}
c = ChainMap(env, defaults)
print(c, len(c), list(c), "color" in c, "x" in c, bool(c))
print(c["user"], c["color"], c.get("x"), c.get("x", "none"), c.get("user"))
c["color"] = "blue"
print(env, defaults)
del c["color"]
print(c["color"], c.maps)
try:
    del c["color"]
except KeyError as e:
    print("KeyError", e)
try:
    c["missing"]
except KeyError as e:
    print("KeyError", e)
print(sorted(c.items()), sorted(c.keys()), sorted(c.values()))
print(c.keys(), c.items(), c.values())
d = c.new_child()
d["user"] = "root"
print(d, d["user"], d.parents["user"], d.parents == c, d == c)
print(c.new_child({"k": "v"}), c.new_child(k="w"))
cp = c.copy()
cp["user"] = "other"
print(c["user"], cp["user"])
print(c.pop("user"), c.pop("user", "gone"), c["user"])
try:
    c.pop("user")
except KeyError as err:
    print("KeyError", err)
try:
    c.popitem()
except KeyError as err:
    print("KeyError", err)
print(c.setdefault("color", "z"), c.setdefault("new", "y"), c)
c.update({"a": "1"})
c |= {"b": "2"}
print(c, c | {"z": "9"})
c.clear()
print(c, dict(c))
n = ChainMap({"a": 1}, {"b": 2, "a": 3})
print(n["a"] + n["b"], sum(n.values()), list(n))
for k in n:
    print(k, n[k])
f = ChainMap(defaultdict(int))
print(f["zero"], len(f))
