# issues/244: one __init__ over a chain of classes that read different fields,
# one of them (`flag`) read by none.
class C0:
    def __init__(self, i):
        self.tag = i%2==0
        self.n = i*3+1
        self.flag = [i,i]
        self.zz = [i,i]
    def show(self):
        return 'C0 %d' % (self.n, )
class C1(C0):
    def __init__(self, i):
        super().__init__(i)
    def show(self):
        return 'C1 %s %d %s' % (self.tag, self.n, self.zz, )
class C2(C1):
    def __init__(self, i):
        self.mm = i*0.5
        super().__init__(i)
    def show(self):
        return 'C2 %s %d' % (self.tag, self.n, )
class C3(C2):
    def __init__(self, i):
        super().__init__(i)
        self.k2 = [i,i]
    def show(self):
        return 'C3 %s' % (self.tag, )
class C4(C3):
    def __init__(self, i):
        self.w = (i,'t')
        super().__init__(i)
    def show(self):
        return 'C4 %s %d %.1f %s' % (self.tag, self.n, self.mm, self.k2, )
def num(s):
    return len(s)
o0 = C4(num('x'))
o1 = C1(num('xx'))
o2 = C2(num('xxx'))
o3 = C0(num('xxxx'))
o4 = C3(num('xxxxx'))
print(o0.show())
print(o1.show())
print(o2.show())
print(o3.show())
print(o4.show())
