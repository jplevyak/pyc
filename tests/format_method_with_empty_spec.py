class M:
    def __init__(self, a): self.a = a
    def __format__(self, spec): return "M%d<%s>" % (self.a, spec)
class N:
    def __str__(self): return "N!"
print(f"{M(1)} {M(2):x} {N()} {3} {'s'} {2.5} {None} {[1]} {(1, 'a')} {True}")
print("{} {:>4} {}".format(M(3), 7, N()), format(M(4)), format(M(5), "q"), format(N()))
for o in (M(6), N()): print(f"{o}")
