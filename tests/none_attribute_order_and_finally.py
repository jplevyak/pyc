order = []
def arg(): order.append("arg"); return 1
class A:
    def g(self, x): order.append("g"); return x
def pick(i): return A() if i else None
for i in range(2):
    try: pick(i).g(arg())
    except AttributeError as e: order.append(type(e).__name__)
print(order)
def f(i):
    try: return pick(i).g(5)
    finally: order.append("fin")
try: f(0)
except Exception as e: print(type(e).__name__, e)
print(f(1), order[-1])
class C:
    def __enter__(self): return self
    def __exit__(self, t, v, tb): print("exit", v); return True
with C(): pick(0).g(1)
print("done")
