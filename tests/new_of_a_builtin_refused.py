# issues/256: a __new__ in a subclass of a builtin type is refused.
class I(int):
    def __new__(cls, v):
        return super().__new__(cls, v + 1)
print(I(3))
