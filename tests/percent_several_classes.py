class A:
    def __repr__(self): return "A!"
class C(A): pass
class R(A):
    def __repr__(self): return "R!"
class B(A):
    def __init__(self): self.y = 1
def pick(i): return A() if i==0 else B() if i==1 else C() if i==2 else R()
print("%r" % A())
for i in range(4):
    o = pick(i)
    print("%r" % o)
