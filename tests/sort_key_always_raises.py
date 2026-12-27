# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
class B:
    def __str__(self): raise E("no")
try: print(list(map(str, [B()])))
except E as e: print("caught", e)
try: print(sorted([B(), B()], key=str))
except E as e: print("caught", e)
def bad(x): raise ValueError("no")
def f2():
    try: print(sorted([3, 1], key=bad))
    except ValueError as e: print("caught", e)
f2()
