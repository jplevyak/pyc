# issues/272: library code stops where a function it calls raises.
def f(x):
    print("f", x)
    if x == 2: raise ValueError("v" + str(x))
    return x
def g(xs): return [f(x) for x in xs]
try: print(g([1, 2, 3]))
except ValueError as e: print("caught", e)
try: print([f(x) for x in [1, 2, 3]])
except ValueError as e: print("caught", e)
try: print({f(x): 1 for x in [1, 2, 3]})
except ValueError as e: print("caught", e)
def h():
    try: return [y for y in [1, 2, 3] if f(y)]
    except ValueError as e: return [0]
print(h())
class C:
    try: a = [f(x) for x in [1, 2, 3]]
    except ValueError as e: a = [7]
print(C.a)
k = lambda xs: [f(x) for x in xs]
try: print(k([1, 2, 3]))
except ValueError as e: print("caught", e)
