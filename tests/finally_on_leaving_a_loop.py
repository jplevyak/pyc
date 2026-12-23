def f(x):
    try:
        return x * 2
    finally:
        print("fin", x)
v = f(3)
print(v + 1)
def g(xs):
    out = []
    for x in xs:
        try:
            if x == 2: break
            try:
                if x == 1: continue
                out.append(x)
            finally:
                out.append(-x)
        finally:
            out.append(100)
    return out
print(g([0, 1, 5, 2, 9]))
class CM:
    def __enter__(self): return self
    def __exit__(self, t, v, tb): print("exit", t is None)
def h(x):
    with CM():
        try:
            with CM():
                if x: return "early"
        finally:
            print("mid")
    return "late"
print(h(True), h(False))
def k(s):
    try:
        return int(s)
    except ValueError:
        return -1
    finally:
        print("k", s)
print(k("12") + k("zz"))
def m():
    while True:
        try:
            try:
                return "m"
            finally:
                break
        finally:
            print("m2")
    return "broke"
print(m())
def gen():
    try:
        for i in range(3):
            try:
                if i == 1: continue
                yield i
            finally:
                print("gf", i)
        return
    finally:
        print("gen end")
print(list(gen()))
def early(n):
    try:
        if n > 1: return
        print("n", n)
    finally:
        print("e", n)
early(1); early(2)
