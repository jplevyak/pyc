def g():
    yield 1
    raise ValueError("inside")
it = g()
print(next(it))
try: next(it)
except ValueError as e: print("VE", e)
def outer():
    r = yield from inner()
    print("inner gave", r)
    return r + 1
def inner():
    yield 7
    return 8
o = outer()
print(next(o))
try: next(o)
except StopIteration as e: print(e.value)
