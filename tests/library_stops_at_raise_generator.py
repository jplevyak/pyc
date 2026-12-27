# issues/272: library code stops where a function it calls raises.
class E(Exception): pass
def g(n):
    for i in range(n):
        if i == 2: raise E("gen")
        print("y", i)
        yield i
def t(f):
    try: print(f())
    except E as e: print("caught", e)
t(lambda: list(zip(g(5), [1, 2, 3, 4])))
t(lambda: list(enumerate(g(5))))
t(lambda: sum(g(5)))
t(lambda: max(g(5)))
t(lambda: sorted(g(5)))
t(lambda: tuple(g(5)))
t(lambda: set(g(5)))
t(lambda: any(g(5)))
t(lambda: [x for x in map(lambda v: v, g(5))])
def u(): return ",".join([str(x) for x in g(5)])
t(u)
def w():
    l = [9]
    try: l.extend(g(5))
    except E: print("in", l)
    return l
t(w)
def ns():
    l = [9]
    try: l += g(5)
    except E: print("in", l)
    return l
t(ns)
def g2():
    yield 1
    raise ValueError("g")
def f(v):
    r = 0
    for x in v: r = x
    return r
try: print(f(g2()))
except ValueError as e: print("caught", e)
