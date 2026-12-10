# ifa/issues/217: two tuple CreationSets, (str, None) and (str, int), read
# through tuple.__getitem__ at the 16-byte {None, int} stride while each
# lays out 8-byte fields. It printed 3 for the None (issues/048 exposed it);
# refused until the tuples share a per-position layout. CPython prints
# None, 3.
ts = [("a", None), ("b", 3)]
for t in ts:
    print(t[1])
