# One call reaches versions of a method that return a number, and None or a
# number: each is called by its own return type.
class A:
    def __init__(self, v):
        self.v = v
    def m(self):
        if isinstance(self.v, int):
            return self.v + 1
        return None
def go(c):
    o = A(1) if c > 0 else A("x")
    r = o.m()
    if r is None:
        return "none"
    return str(r)
print(go(1))
print(go(0))
