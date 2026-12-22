# ifa/225: enumerate(x) is given its `start` by the frontend. A program's own
# `enumerate`, at module level or local, is not the builtin.
def f(l):
    enumerate = lambda x: x[0]
    return enumerate(l)
def g(l):
    for i, v in enumerate(l):
        print(i, v)
print(f([7, 8]))
print(len(list("ab")))
g("ab")
print(list(enumerate("xy")), list(enumerate("xy", 1)))
