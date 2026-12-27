# issues/270
def dbl(x): return x * 2
def yes(x): return True
class A:
    def __init__(self, x): self.x = x
    def __str__(self): return "A" + str(self.x)
def text():
    for f in [str, repr, ascii]: print(f("a b"))
    for f in (str, dbl): print(f("q"))
def count():
    for f in (int, len, ord): print(f("5"))
    conv = {"n": int, "size": len, "ord": ord}
    for k in sorted(conv): print(k, conv[k]("7"))
def truth():
    for f in [bool, yes]: print(f(""))
def seq():
    for f in (sorted, list): print(f([3, 1, 2]))
    for f in (tuple, list): print(len(f([1, 2])))
def user():
    for f in [str, A]: print(str(f(5)))
def which():
    for t in (int, str): print(t is int, isinstance(3, t))
def pick(n):
    if n == 0: return int
    if n == 1: return len
    return None
def maybe():
    for i in range(3):
        f = pick(i)
        if f is None: print("none")
        else: print(f("77"))
def errors():
    for f in (int, len):
        try: print(f("x"))
        except ValueError as e: print("caught", e)
text(); count(); truth(); seq(); user(); which(); maybe(); errors()
