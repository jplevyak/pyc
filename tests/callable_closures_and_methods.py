def mk(n):
    def add(x): return x + n
    return add
def plain(x): return x + 100
class B:
    def g(self, x): return x + 1
for f in [mk(5), plain, lambda x: x * 2, B().g]:
    print(f(3))
