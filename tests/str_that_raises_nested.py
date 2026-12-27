class E(Exception): pass
class V:
    def __str__(self): raise E("s")
    def __repr__(self): raise E("r")
class W:
    def __init__(self, v): self.v = v
    def __str__(self): return "W(" + str(self.v) + ")"
    def __repr__(self): return f"W<{self.v!r}>"
def show(x):
    return "[" + str(x) + "]"
def loud(x):
    print("before", x, "after")
    return 1
for v in (V(), V()):
    try: print(show(v))
    except E as e: print("1", e)
    try: print(show(W(v)))
    except E as e: print("2", e)
    try: loud(W(v))
    except E as e: print("|3", e)
    try: print([W(v), W(v)])
    except E as e: print("4", e)
    try: print(f"{W(v)}" + "%s %d" % (W(v), 3))
    except E as e: print("5", e)
print(show(W(3)), [W("a")], (W(1), W(2)))
