# str() and repr() of an empty set and of a range (issues/closed/243): `{}` and
# `<instance>` were printed.
s = set()
print(s, repr(s), [s])
s.add(1)
print(s)
s.discard(1)
print(s, str(s))
print(range(3), range(1, 9, 2), repr(range(2, 5)), str(range(0)), [range(1)], range(5, 0, -1))
print("%s and %r" % (range(2), range(2)), f"{range(4)}")
