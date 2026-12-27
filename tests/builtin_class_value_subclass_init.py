# issues/269: a subclass called through a value is still the subclass.
class D2(dict):
    def __init__(self, a, b):
        self.a = a
        self["k"] = b
x = D2(1, 2)
f = D2
y = f(3, 4)
print(x["k"], y.a)
