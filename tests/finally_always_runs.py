def check(n):
    if n == "zz": raise ValueError(n)
    return n
def a(x):
    try:
        if x == 1: return "ret"
        if x == 2: raise KeyError("k")
        print("body")
    finally:
        print("fin %s" % check("a"))
        print("last")
    return "end"
def b():
    try:
        raise KeyError("k")
    finally:
        return "swallowed"
def c():
    try:
        raise KeyError("k")
    finally:
        check("zz")
def d():
    for i in range(3):
        try:
            if i == 1: raise KeyError("k")
            if i == 0: continue
            print("i", i)
        finally:
            print("f%d" % i)
            if i == 1: continue
    return "d"
def e():
    try:
        try:
            raise KeyError("k")
        finally:
            try:
                check("zz")
            except ValueError as v:
                print("inner", v)
            print("after inner")
    except KeyError:
        print("outer")
print(a(0)); print(a(1))
try: a(2)
except KeyError: print("K")
print(b())
try: c()
except ValueError as v: print("V", v)
print(d())
e()
