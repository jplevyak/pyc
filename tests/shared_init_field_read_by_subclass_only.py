# One `__init__` serves a class and its subclass, and only the subclass's
# method reads `flag`. The store in the shared body was dropped, judged by the
# first class's field alone, and the read gave False (issues/closed/244).
class P:
    def __init__(self, width, flag):
        self.width = width
        self.flag = bool(flag)
        self.n = width * 2
    def show(self):
        return "P %d" % self.width
class Up(P):
    def show(self):
        return "Up %d %s %d" % (self.width, self.flag, self.n)
def make(i):
    return i % 2 == 0
print(P(1, make(1)).show())
print(Up(2, make(2)).show())
print(Up(3, make(3)).show())
