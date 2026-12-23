# A method call whose targets return different C types (ifa/228): None from
# one class and an int, float or bool from another. The slot call used the
# site's {None, int} type for both, so each result was read from the wrong
# registers and the answers came out swapped, with no warning.


class Tz:
    def dst(self, when):
        raise NotImplementedError("a subclass must override dst()")

    def scale(self):
        return None

    def on(self):
        return None

    def plain(self):
        return 1


class Fixed(Tz):
    def dst(self, when):
        return None

    def on(self):
        return True


class Summer(Tz):
    def dst(self, when):
        return when + 1

    def scale(self):
        return 2.5

    def plain(self):
        return 0


for t in [Fixed(), Summer(), Fixed()]:
    d = t.dst(4)
    print(d is None, d, t.scale(), t.on(), t.plain())


class When:
    def __init__(self, n, tz=None):
        self.n = n
        self.tz = tz

    def dst(self):
        return None if self.tz is None else self.tz.dst(self.n)


for w in [When(1), When(2, Fixed()), When(3, Summer())]:
    print(w.n, w.dst())
try:
    When(4, Tz()).dst()
except NotImplementedError as e:
    print("NotImplementedError:", e)
