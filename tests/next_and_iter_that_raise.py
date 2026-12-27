def g():
    yield 1
    raise ValueError("g")
i = g()
print(next(i))
try: print(next(i, 5))
except ValueError as e: print("caught", e)
c = [0]
def f():
    c[0] += 1
    if c[0] == 3: raise KeyError("k")
    return c[0]
it = iter(f, 9)
try:
    for x in it: print(x)
except KeyError as e: print("caught", e)
