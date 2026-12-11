# ifa/issues/217: two tuple CreationSets, (str, None) and (str, int), read
# through one tuple.__getitem__. Each laid out 8-byte fields, and the read
# addressed them at the 16-byte {None, int} stride: it printed 3 for the
# None (issues/048 exposed it). Clone now lays position 1 out as {None, int}
# in both, and a constant index over the union is a field read.
import sys
ts = [("a", None), ("b", 3)]
for t in ts:
    print(t[1], t[1] is None)
print([t[1] for t in ts], ts[0] == ts[1], ts[1] == ("b", 3))
