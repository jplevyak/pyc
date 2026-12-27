# issues/271: sort, min and max call key once per element, in order.
class E(Exception): pass
def k(x):
    print("key", x)
    return x
def neg(x):
    print("neg", x)
    return -x
print(sorted([5], key=k))
print(sorted([3, 1, 2], key=k))
l = ["b", "a", "c"]
l.sort(key=k, reverse=True)
print(l)
print(min(3, 1, 2, key=neg), max(3, 1, 2, key=neg), min(1, 2, key=k), max(4, 1, 9, 2, 7, key=k))
def bad(x):
    if x == 2: raise E("two")
    return x
m = [3, 2, 1]
try: m.sort(key=bad)
except E as e: print("caught", e, m)
try: print(min(3, 2, 1, key=bad))
except E as e: print("caught", e)
print(sorted([], key=k))
