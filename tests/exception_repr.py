class My(Exception): pass
class Msg(Exception):
    def __init__(self, n):
        self.n = n
    def __str__(self): return "n=" + str(self.n)
class R(Exception):
    def __repr__(self): return "R!"
print(repr(ValueError("x")), repr(ValueError()), repr(My("it's")), repr(My()))
print(repr(R("a")), str(R("a")))
for e in [ValueError("x"), KeyError("k"), IndexError("i"), TypeError("t")]:
    print(repr(e), str(e))
try: raise My("boom")
except Exception as e:
    print(repr(e), f"{e!r}", [e])
