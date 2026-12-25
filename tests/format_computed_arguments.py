# issues/201: a format not known at compile time. A tuple with a run-time
# length was passed as one pointer and segfaulted; an argument that did not
# fit its conversion printed its address.
def fmt(s):
    r = ""
    for c in s:
        r += c
    return r


def show(f, a):
    try:
        print(fmt(f) % a)
    except (TypeError, ValueError, KeyError, OverflowError) as e:
        print("error:", e)


print(fmt("[%s|%s]") % tuple(["u", "v"]))
print(fmt("%d-%d") % tuple([1, 2]), fmt("%.1f %.2f") % tuple([1.5, 2.25]))
print(fmt("%d %d") % (1, 2, 3)[1:], fmt("%s") % tuple(["a"]))
show("%d %d", tuple([1]))
show("%d", tuple([1, 2]))
show("%d", tuple(["x"]))

print(fmt("%5d|%-5d|%+d|%05d|%x|%X|%o") % (1, 2, 3, 4, 255, 255, 8))
print(fmt("%5.1f%%|%-8.2e|%g|%d") % (2.25, 3, 0.5, 3.99))
print(fmt("%5s|%-5s|%.2s|%r|%a") % ("a", "b", "cde", "q", "q"))
print(fmt("%s %s %s %s") % (None, True, [1, 2], {"k": 1}))
print(fmt("%c%c") % ("x", 65), fmt("%d") % True, fmt("%s") % 1.0)
print(fmt("%*d|%-*d|%.*f") % (5, 3, 4, 2, 1, 2.25))
print("%*d|%*d|" % (5, 3, -5, 3))
print(fmt("%(a)d-%(b)03d") % {"a": 1, "b": 2}, "%(n)s" % {"n": "v"})
print(fmt("plain") % (), fmt("100%%") % ())

show("%d", "x")
show("%x", 2.5)
show("%f", None)
show("%c", "xy")
show("%d %d", 1)
show("%d %d", (1, "b"))
show("plain", 5)
show("%y", 1)
show("%d%", 1)
show("%(k)s", 5)
show("%(k)s", {"j": 1})


class D(dict):
    pass


show("%d", (D(a=1),))
show("%d", ([1],))

# A `*` width or precision, length modifiers, keys, and which error is reported.
print(fmt("%*d|%-*s|%.*f|%*.*f|%s") % (5, 3, 4, "ab", 1, 2.25, 8, 3, 1.5, "end"))
print(fmt("%% %*d %%") % (4, 7), fmt("%ld %hd") % (1, 2))
print(fmt("%(a(b)c)s|%(k)5s") % {"a(b)c": "x", "k": "y"})
show("%*d", ("x", 1))
show("%*d", (1,))
show("%(k", {"k": 1})
show("%(k)", {"k": 1})
show("ab%-5", 1)
show("%d %d", ("a", None))


class Bad:
    def __str__(self):
        raise ValueError("bad str")


show("%s|%d", (Bad(), 1))
show("%s|%d", (Bad(), "x"))
