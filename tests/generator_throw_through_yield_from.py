def inner():
    try:
        r = yield 1
        print("inner got", r)
        yield 2
    except ValueError as e:
        print("inner caught", e)
        yield 50
    finally:
        print("inner fin")
    return "ret"
def outer():
    try:
        v = yield from inner()
        print("result", v)
        yield 99
    except KeyError as e:
        print("outer caught")
        yield 77
    finally:
        print("outer fin")
o = outer()
print(next(o))
print(o.throw(ValueError("a")))
print(next(o))
o.close()
o = outer()
print(next(o))
print(o.throw(KeyError("a")))
o.close()
o = outer()
print(next(o))
o.close()
print("end")
