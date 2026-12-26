class A:
    def g(self, x): return x + 2
class B:
    def g(self, x): return x + 3
def pick(i): return A() if i == 0 else B() if i == 1 else None
for i in range(3):
    try: print(pick(i).g(i))
    except AttributeError as e: print("AE", e)
