# issues/270
def ap(x, k=1): return x * k
def ap2(x, k=2, j=1): return x * k * j
for f in (ap, ap2, str): print(f("q"))
for g in (ap, ap2): print(g("q", 3))
def three():
    for f in (ap, str, ap2, repr): yield f("z")
print(list(three()))
def show(x): return "<" + str(x) + ">"
def a(v):
    for f in (str, show, repr): print(f(v))
a("s"); a(3); a([1]); a(2.5)
def b():
    for f in (show, str): print(f(3) + show("x"))
b()
def c():
    for f in (sorted, list): print(f([3, 1, 2]))
c()
