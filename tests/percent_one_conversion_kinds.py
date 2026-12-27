from collections import namedtuple
P = namedtuple("P", "a b")
Q = namedtuple("Q", "a")
class A:
    def __index__(self): return 7
    def __float__(self): return 1.5
    def __str__(self): return "A"
def f(x): return "<%s>" % x
print(f(1), f("s"), f((2,)), f([1, 2]), f(None), f(2.5), f(A()), f(Q(4)), f({"k": 1}), f(b"b"))
for x in ((1, 2), (), P(1, 2)):
    try: print("%s" % x)
    except TypeError as e: print("TE", e)
print("%d %%" % 5, "%5.2f|" % 1.5, "%x" % 255, "%c" % "z", "%c" % 65, "%r" % "q", "%-5s|" % "ab", "%d" % A(), "%f" % A())
try: print("%d" % "s")
except TypeError as e: print("TE", e)
t = (3,)
print("%d" % t, "%s" % (t,), "%s" % [t])
def opt(i): return A() if i else None
for i in range(2): print("got %s" % opt(i))
