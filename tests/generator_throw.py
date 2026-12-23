def g():
    n = 0
    while True:
        try:
            x = yield n
            print("got", x)
            n += 1
        except ValueError as e:
            print("caught", e)
            n += 100
        finally:
            print("fin")
it = g()
print(next(it))
print(next(it))
print(it.throw(ValueError("boom")))
print(next(it))
try:
    it.throw(TypeError("out"))
except TypeError as e:
    print("escaped", e)
try:
    next(it)
except StopIteration:
    print("done")
try:
    it.throw(ValueError("late"))
except ValueError as e:
    print("late", e)
