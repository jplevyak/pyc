# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
def f(x):
    print("f", x)
    if x >= 2: raise E("at " + str(x))
    return x
def t1():
    try: print(list(map(f, [1, 2, 3])))
    except E as e: print("caught", e)
def t2():
    try: print(list(filter(f, [1, 2, 3])))
    except E as e: print("caught", e)
def t3():
    try: print(max([1, 2, 3], key=f))
    except E as e: print("caught", e)
class V:
    def __init__(self, n): self.n = n
    def __eq__(self, o):
        print("eq", self.n)
        if self.n >= 2: raise E("eq " + str(self.n))
        return False
def t4():
    try: print(V(9) in [V(1), V(2), V(3)])
    except E as e: print("caught", e)
def t5():
    try: print([V(1), V(2), V(3)].index(V(0)))
    except E as e: print("caught", e)
t1(); t2(); t3(); t4(); t5()
