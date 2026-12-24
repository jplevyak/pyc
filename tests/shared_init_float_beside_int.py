# issues/244: `n` is an int in P where Up has a float of its own.
class P:
    def __init__(self, width, flag):
        self.width = width
        self.flag = flag
        self.n = width * 2
        self.w = [width]
    def show(self):
        return "P %d %s %d %d" % (self.width, self.flag, self.n, len(self.w))
class Up(P):
    def __init__(self, width, flag):
        super().__init__(width, flag)
        self.more = 1.5
    def show(self):
        return "Up %d" % self.width
class V(P):
    def show(self):
        return "V"
def make(i):
    return i % 2 == 0
print(P(2, make(2)).show())
print(Up(3, make(3)).show())
print(V(4, make(4)).show())
