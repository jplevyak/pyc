# issues/273
def ok(s, r):
    print("guard", s)
    return r
def f(v):
    match v:
        case 1 | 2 if ok("or", v == 2): return "or"
        case 3 if ok("three", True): return "three"
        case x if ok("cap", x > 10): return "big"
        case _: return "other"
for i in (1, 2, 3, 4, 11): print(f(i))
def g(v):
    match v:
        case [a, 0] if ok("seq", a > 1): return a
        case [a, b] if ok("seq2", a > b): return a - b
        case [a, *r] if ok("star", len(r) > 1): return len(r)
        case _: return -1
for l in ([2, 0], [1, 0], [3, 1], [1, 3], [1, 2, 3], [1]): print(g(l))
def m(d):
    match d:
        case {"a": 1, "b": x} if ok("map", x > 1): return x
        case {"a": y, **rest} if ok("rest", len(rest) == 0): return y
        case {}: return 0
for d in ({"a": 1, "b": 2}, {"a": 1, "b": 0}, {"a": 5}, {"z": 1}): print(m(d))
def n(v):
    match v:
        case None if ok("none", True): return "none"
        case s if ok("s", True): return "str"
print(n(None), n("x"))
def t(b):
    match b:
        case True if ok("true", False): return 1
        case False if ok("false", True): return 2
        case _: return 3
print(t(True), t(False))
