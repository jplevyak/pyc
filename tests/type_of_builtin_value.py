class A:
    pass
def k(x):
    if type(x) is int:
        return "int"
    if type(x) == str:
        return "str"
    if type(x) in (list, tuple):
        return "seq"
    if type(x) is A:
        return "A"
    if type(x) is bool:
        return "bool"
    return type(x).__name__
print(k(1), k("s"), k([1]), k((1, "a")), k(A()), k(True), k(2.5), k(None), k({1}), k(b""))


def same(v):
    return v


print(type(3) is int, type(3) is float, type(same(4)) is int)
print(type(2.5) is float, type(same(2.5)) == float)
print(type("a") is str, type("a") == str, type("a") != str)
print(type(True) is bool, type(True) is int, type(1 < 2) is bool)
print(type(b"a") is bytes, type(b"a") is str)
print(type([1]) is list, type([1]) is tuple, type([1]) == type(["a"]))
print(type((1, 2)) is tuple, type((1, "a")) is tuple, type((1, 2)) == type(("a",)))
print(type({1: 2}) is dict, type({1}) is set, type({1}) is dict)
print(type(None) is type(None), type(None) is int)
print(type(3) is type(4), type(3) == type(2.5), type("a") is type("b"))
print(type(3).__name__, type(2.5).__name__, type("a").__name__, type(True).__name__)
print(type([1]).__name__, type((1,)).__name__, type({1: 2}).__name__, type({1}).__name__)
print(int.__name__, float.__name__, str.__name__, bool.__name__, list.__name__, bytes.__name__)
print(type(3), type("a"), int)
print(type(None).__name__, type(b"a").__name__)
print(type(3) in (int, float), type("a") in (int, float), type("a") in [str])
print([type(x) is int for x in [1, 2]], [type(x) is str for x in ["a"]])
t = type(3)
print(t is int, t == str)
print(int is int, int == int, int is float, str is not int)
print(int, [int], str(list))
