# ifa/191's other half: a None initial value that IS read before the
# overwrite (here by a method __init__ calls) stays in the field's type. The
# {None, int} field used to be refused; since issues/048 (2026-12-10) it is
# an int and a None flag, and pyc prints CPython's None, then 6.
class A:
    def __init__(self):
        self.x = None
        self.show()
        self.x = 5

    def show(self):
        print(self.x)

a = A()
print(a.x + 1)
