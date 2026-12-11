# issues/196: a class default that only ever holds None lives in the
# prototype as a pointer, while an instance that also stores a number there
# holds a {None, S}. An instance is the prototype's bytes copied into its
# own layout, so each such member is converted at the copy: copied as is,
# an instance that never wrote the field read its default as a number.
class A:
    x = None
    y = None
    def __init__(self, k):
        if k == 1:
            self.x = 1.5
        if k == 2:
            self.y = 7
    def show(self):
        print(self.x, self.y)

A(1).show()
A(0).show()
A(2).show()
a = A(0)
a.x = 2.5
a.show()

class E:
    lineno = None
    def __init__(self, k):
        if k:
            self.lineno = 2

x = E(1)
y = E(0)
print(x.lineno, y.lineno)
