# issues/269: the conversion called through a value can raise.
def f():
    try: print(list(map(int, ["1", "x"])))
    except ValueError as e: print("caught", e)
f()
class E(Exception): pass
class B:
    def __str__(self): raise E("no")
try: print(list(map(str, [B()])))
except E as e: print("caught", e)
try: print(sorted([B(), B()], key=str))
except E as e: print("caught", e)
def g():
    yield 1
    raise E("g")
try: print(list(map(list, [g()])))
except E as e: print("caught", e)
