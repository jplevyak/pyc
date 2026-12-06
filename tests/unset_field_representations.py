# issues/219: the three ways a field the class may leave unset says so:
# a pointer that is never None is NULL until stored (right), a None-able
# pointer holds a sentinel (up), and an int has a set bit (size).
class Col:
    def __init__(self, name):
        self.name = name

    def link(self, other, up):
        self.right = other      # always a Col: NULL means unset
        self.up = up            # Col or None: the sentinel
        self.size = 0           # int: the bit


def show(c):
    try:
        print(c.right.name)
    except AttributeError as e:
        print("AttributeError:", e)
    try:
        print(c.up is None)
    except AttributeError as e:
        print("AttributeError:", e)
    try:
        print(c.size)
    except AttributeError as e:
        print("AttributeError:", e)


a = Col("a")
b = Col("b")
show(a)
a.link(b, None)
show(a)
b.link(a, a)
show(b)
print(b.up.name, a.right.right.name)
