# ifa/216: a later operand of a short-circuit `or` / `and` reuses the earlier
# operand's load of a module variable, so the narrowing of `best is None`
# reaches `x < best` (ifa/177 did this for an `if`'s branch only). A store
# in a later operand (`:=`) must still load the cell afresh.
best = None
for x in [4, 0, 9]:
    if best is None or x < best:
        best = x
print(best)

top = None
for x in [4, 0, 9]:
    if not (top is not None and x <= top):
        top = x
print(top)

lim = None
hits = 0
for x in [3, 7, 1]:
    if lim is None or lim > 2 and x < lim:
        hits += 1
    lim = x
print(hits)

w = None
print(w is None or (w := 5) > 3, w)
v = 7
print(v is None or (v := 1) > 3, v)
