# issues/173 item 1: stores through self.__class__ and type(self).
class W:
    n = 0
    def f(self):
        self.__class__.n += 1
    def h(self):
        type(self).n += 10
w = W()
u = W()
w.f()
print(w.n, u.n, W.n)
w.h()
print(w.n, u.n, W.n)
