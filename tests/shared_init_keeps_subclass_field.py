# issues/244: Up keeps its own `nn` where P keeps `n`, which Up never reads.
# The shared P.__init__ must not store `n` over it.
class P:
    def __init__(self, width, flag):
        self.width = width
        self.flag = flag
        self.n = width * 2
        self.w = [width]
    def show(self):
        return "P %d %s %d %d" % (self.width, self.flag, self.n, len(self.w))
class Up(P):
    def __init__(self, width, flag, more):
        self.nn = more
        super().__init__(width, flag)
    def show(self):
        x = str(self.nn)
        return "Up %d " % self.width + x
def make(i):
    return i % 2 == 0
print(P(2, make(2)).show())
print(Up(3, make(3), [1]).show())
