# `and` / `or` / `not` as conditions, and asserts inside try (issues/226).
def f(x):
    assert x > 0, "neg " + str(x)
    return x
def g(x):
    try:
        assert x > 0 and x < 5, "range"
        print("ok", x)
    except AssertionError as e:
        print("bad", e)
    finally:
        print("fin")
for i in [1, 0, 7]:
    g(i)
    try:
        print(f(i))
    except AssertionError as e:
        print("caught", e)
i = 0
while not (i > 3 or i == 2) and i < 10:
    i += 1
    if i == 1 and (i or f(-1)): continue
    print(i)
else:
    print("else", i)
while i < 9 and True:
    i += 1
    if i == 5: break
else:
    print("no")
def h(a, b):
    if not (a and b): return "none"
    elif a > 1 or b > 1: return "big"
    else: return "small"
print(h(0, 1), h(1, 1), h(2, 1), h(1, 3), h([], "s") if False else "")
assert i == 5
assert i == 5 and i
def pick(node_kind, ok):
    assert node_kind == 1 or node_kind == 2 or node_kind == 3
    if node_kind == 2: return "-"
    assert node_kind == 1 or ok, "kind"
    return "v" if node_kind == 1 and ok else "w"
print(pick(2, True), pick(1, True), pick(3, True), pick(1, False))
