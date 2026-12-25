# issues/209: f(*t) of a float tuple into a method that stores its arguments and
# returns None emitted an invalid cast on both backends.
class P:
    def g(self, a, b):
        self.a = a
        self.b = b
t = (3.5, 2.5)
p = P()
p.g(*t)
print(p.a, p.b)
