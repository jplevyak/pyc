def h(tag):
    try:
        yield 1
        yield 2
    finally:
        print("cleanup", tag)
a = h("a")
print(next(a))
a.close()
a.close()
print(list(a))
b = h("b")
b.close()
print(list(b))
c = h("c")
try:
    c.throw(KeyError("k"))
except KeyError:
    print("unstarted")
print(list(c))
def bad():
    try:
        yield 1
    except GeneratorExit:
        print("no")
    yield 2
d = bad()
next(d)
try:
    d.close()
except RuntimeError as e:
    print(e)
def swallow():
    try:
        yield 5
    except ValueError:
        return
s = swallow()
next(s)
try:
    s.throw(ValueError("x"))
except StopIteration:
    print("stopped")
for i in h("loop"):
    print(i)
