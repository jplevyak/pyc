# issues/226: a guard's load of a field is reused only while nothing can have
# changed the field. Each function changes it (or may) in another way.
class A:
    def __init__(self, n):
        self.n = n
    def who(self):
        return "A" + str(self.n)
class B:
    def __init__(self, n):
        self.n = n
    def who(self):
        return "B" + str(self.n)
class Box:
    def __init__(self, f):
        self.f = f          # stored elsewhere too
        self.only = f       # only here
        self.count = 0
    def swap(self):
        self.f = B(9)
        return True
class Prop:
    def __init__(self):
        self.k = 0
    @property
    def cur(self):
        self.k += 1
        return A(self.k) if self.k % 2 else B(self.k)
class Re:
    def __init__(self, v):
        self.r = v
        if v is None:
            self.r = A(0)
    def again(self):
        self.__init__(B(5))
class Truthy:
    def __init__(self, box):
        self.box = box
    def __bool__(self):
        self.box.f = B(7)
        return True

def direct(x):
    if isinstance(x.f, A):
        return x.f.who()
    return "no"
def stored(x):
    if isinstance(x.f, A):
        x.f = B(1)
        return x.f.who()
    return "no"
def alias(x, y):
    if isinstance(x.f, A):
        y.f = B(2)
        return x.f.who()
    return "no"
def called(x):
    if isinstance(x.f, A):
        x.swap()
        return x.f.who()
    return "no"
def called_and(x):
    if isinstance(x.f, A) and x.swap() and x.f.who() == "B9":
        return x.f.who()
    return "no"
def rebound(x, y):
    if isinstance(x.f, A):
        x = y
        return x.f.who()
    return "no"
def looped(x):
    out = []
    if isinstance(x.f, A):
        for i in range(3):
            out.append(x.f.who())
            x.f = B(i)
    return out
def while_(x):
    out = []
    while isinstance(x.f, A):
        out.append(x.f.who())
        if x.f.n > 1:
            x.f = B(0)
        else:
            x.f = A(x.f.n + 1)
    out.append(x.f.who())
    return out
def only(x):
    if isinstance(x.only, A):
        x.swap()
        return x.only.who() + x.f.who()
    return "no"
def asserted(x):
    assert isinstance(x.only, A)
    x.swap()
    return x.only.who()
def early(x):
    if not isinstance(x.f, A):
        return "early"
    s = x.f.who()
    x.swap()
    return s + x.f.who()
def prop(p):
    out = []
    if isinstance(p.cur, A):
        out.append(p.cur.who())
        out.append(p.cur.who())
    return out
def reinit(r):
    if isinstance(r.r, A):
        r.again()
        return r.r.who()
    return "no"
def truth(x):
    t = Truthy(x)
    if isinstance(x.f, A) and t and isinstance(x.f, B):
        return x.f.who()
    return "no"
def gen(x):
    if isinstance(x.f, A):
        yield x.f.who()
        yield x.f.who()
def aug(x):
    if x.count == 0:
        x.count += 1
        x.count += x.count
    return x.count
def nested(x):
    def put():
        x.f = B(4)
    if isinstance(x.f, A):
        put()
        return x.f.who()
    return "no"
def tern(x):
    return x.f.who() if isinstance(x.f, A) else "else"
def tern2(x):
    return (x.swap(), x.f.who())[1] if isinstance(x.f, A) else "else"
def unpack(x):
    if isinstance(x.f, A):
        x.f, q = B(3), 1
        return x.f.who() + str(q)
    return "no"
def forstore(x):
    if isinstance(x.f, A):
        for x.f in [B(5), B(6)]:
            pass
        return x.f.who()
    return "no"
def none(x):
    if x.f is None:
        return "none"
    return x.f.who()
def comp(x):
    if isinstance(x.only, A):
        return [x.only.who() for i in range(2)]
    return []
def lam(x):
    if isinstance(x.f, A):
        g = lambda: x.f.who()
        x.f = B(8)
        return g()
    return "no"

def bx():
    return Box(A(1))
print(direct(bx()), direct(Box(B(1))), stored(bx()), alias(bx(), bx()))
s = bx()
print(alias(s, s), called(bx()), called_and(bx()), rebound(bx(), Box(B(3))))
print(looped(bx()), while_(bx()))
print(only(bx()), asserted(bx()), early(bx()), early(Box(B(1))))
print(prop(Prop()), reinit(Re(None)), reinit(Re(A(1))), truth(bx()))
b = bx()
g = gen(b)
print(next(g))
b.f = B(6)
print(next(g))
print(aug(bx()), nested(bx()), tern(bx()), tern(Box(B(1))), tern2(bx()))
print(unpack(bx()), forstore(bx()), none(bx()), comp(bx()), lam(bx()))
