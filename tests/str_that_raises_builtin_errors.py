class T:
    def __init__(self): self.name = None
    def __str__(self): return "T " + self.name.upper()
class U:
    def __init__(self, d): self.d = d
    def __repr__(self): return "U" + str(10 // self.d)
try: print(T())
except AttributeError as e: print("AE", e)
t = T(); t.name = "n"; print(t)
for d in (3, 0):
    try: print(U(d), [U(d)], {1: U(d)})
    except ZeroDivisionError as e: print("ZD")
def go():
    try: return str(U(0))
    finally: print("fin")
try: go()
except ZeroDivisionError: print("out")
