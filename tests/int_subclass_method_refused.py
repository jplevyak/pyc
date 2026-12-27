# issues/221, 269: refused, since the instance would be a plain one.
class I(int):
    def __str__(self): return "I"
x = I(3)
print(x, type(x).__name__)
