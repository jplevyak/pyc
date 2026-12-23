def check(n):
    if n == "zz": raise ValueError(n)
    return n
def tag(name):
    try:
        if name: raise TypeError("esc")
    except ValueError as e:
        print("swallow", e)
    finally:
        print("fin %s" % name)
        print(check(name))
        print("last")
try:
    tag("u")
except TypeError as e:
    print("caught", e)
def tag2(name):
    try:
        raise TypeError("esc")
    finally:
        print(check(name))
        print("last")
try:
    tag2("u")
except TypeError as e:
    print("caught", e)
