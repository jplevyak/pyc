from contextlib import contextmanager
@contextmanager
def tag(name):
    print("<%s>" % name)
    try:
        yield name.upper()
    except ValueError as e:
        print("swallow", e)
    finally:
        print("</%s>" % name)
with tag("b") as t:
    print("body", t)
with tag("i") as t:
    raise ValueError("bad")
try:
    with tag("u"):
        raise TypeError("esc")
except TypeError as e:
    print("caught", e)
