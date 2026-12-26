class A:
    def g(self, x): return x + 2
class B:
    def g(self, x): return x + 3
def pick(i): return A() if i == 0 else B() if i == 1 else None
def f(i):
    o = pick(i)
    m = o.g
    return m(1) + m(2)
for i in range(3):
    try: print(f(i))
    except AttributeError as e: print("AE", e)
    finally: print("fin")
