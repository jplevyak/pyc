# issues/253: a function stored over a method that no instance reaches, since
# the subclass defines its own, is fine; so is one read through the class only.
class B:
    def g(self):
        return 1


class W(B):
    def g(self):
        return 2


def h(self):
    return 3


def callback(x):
    return x + 1


class Config:
    hook = None

    def go(self):
        return Config.hook(5)


B.g = h
Config.hook = callback
print(W().g(), Config().go(), Config.hook(6))
