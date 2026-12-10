# zip takes any two iterables, generators included, pulling a then b.
print(list(zip((x * x for x in range(5)), [9, 8, 7])))
d = {"a": 1, "b": 2}
print(list(zip(d, range(10))))
print(list(zip(range(3), (c for c in "xyz"))))
for i, c in zip(range(2), "pq"):
    print(i, c)
