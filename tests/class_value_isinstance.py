# issues/258: isinstance with a class known only at run time.
class A:
    def __init__(self): self.x = 1
class B(A):
    def __init__(self): self.x = 2
class C:
    def __init__(self): self.y = 3
objs = [A(), B(), C()]
for c in [A, B, C]:
    for o in objs:
        if isinstance(o, c):
            print(c.__name__, type(o).__name__, "yes")
        elif isinstance(o, C):
            print(c.__name__, "C", o.y)
        else:
            print(c.__name__, type(o).__name__, "no")
vals = [None, A()]
for c in [A, C]:
    print([isinstance(v, c) for v in vals])
print([isinstance(3, t) for t in [int, str, A]], [isinstance("s", t) for t in (int, str)])
class Bad(Exception): pass
class Worse(Bad): pass
def attempt(kinds):
    for k in kinds:
        try:
            raise k("x")
        except Exception as e:
            print(type(e).__name__, isinstance(e, k), [isinstance(e, q) for q in kinds])
attempt([Bad, Worse, ValueError])
