import sys
class B:
    def g(self, x, y=2, z=3): return (x, y, z)
    def h(self, x, y=7, z=8): return (z, y, x)
def plain(x, y=0, z=0): return (x + y + z, 0, 0)
b = B()
for f in [b.g, b.h, plain]:
    print(f(1), f(1, 5), f(1, z=9), f(z=4, x=6))
f = b.g if len(sys.argv) > 3 else plain
print(f(1))
f = b.g if len(sys.argv) < 3 else b.h
print(f(2), f is None)
