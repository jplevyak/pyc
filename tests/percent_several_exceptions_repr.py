class My(Exception): pass
class N(Exception):
    def __init__(self, a): self.a = a
class R(ValueError):
    def __str__(self): return "R!"
def f(i):
    if i == 0: raise My("boom")
    if i == 1: raise ValueError("v")
    if i == 2: raise R("r")
    if i == 3: raise KeyError("k")
    if i == 4: raise N("n")
    return [1][i]
for i in range(6):
    try: f(i)
    except Exception as e:
        print("err %r" % e)
        print("%d: %r" % (i, e))
        print(f"{e!r}", "{}".format(e), str(e))
