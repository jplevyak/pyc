class Base(Exception):
    def __init__(self, a): self.a = a
class Sub(Base):
    def __init__(self, x, y):
        super().__init__(x * 2)
        self.y = y
class NoInit(Base): pass
class Many(Exception):
    def __init__(self, a, b, c):
        """doc"""
        self.t = (a, b)
class Zero(Exception):
    def __init__(self): self.q = 1
class Sup(Exception):
    def __init__(self, n): super().__init__("n is " + str(n))
class Empty(Exception):
    def __init__(self, n): super().__init__()
class Own(Exception):
    def __init__(self, n): self.args = "own"
def boom(i):
    if i == 0: raise Base(1)
    if i == 1: raise Sub("x", 2.5)
    if i == 2: raise NoInit(7)
    if i == 3: raise Many(1, "b", [3])
    if i == 4: raise Zero()
    if i == 5: raise Sup(4)
    if i == 6: raise Empty(4)
for i in range(7):
    try: boom(i)
    except Exception as e: print(type(e).__name__, "|", str(e), "|", repr(e))
