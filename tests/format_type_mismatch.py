# issues/200: a %-conversion given a value that does not fit it raises
# CPython's TypeError; it printed the value's address. Constant formats.
def show(f):
    try:
        print(f())
    except (TypeError, OverflowError) as e:
        print("error:", e)


class Index:
    def __index__(self):
        return 7


class Plain:
    pass


show(lambda: "%d" % "x")
show(lambda: "%i" % None)
show(lambda: "%u" % [1])
show(lambda: "%x" % "x")
show(lambda: "%X" % 2.5)
show(lambda: "%o" % None)
show(lambda: "%f" % "x")
show(lambda: "%e" % [1])
show(lambda: "%g" % None)
show(lambda: "%c" % "xy")
show(lambda: "%c" % 2.5)
show(lambda: "%c" % -1)
show(lambda: "%d" % Plain())
show(lambda: "%f" % Plain())
show(lambda: "%s %d" % ("a", "b"))
show(lambda: "%d %d" % ("a", "b"))
print("%d %x %f %c" % (Index(), Index(), Index(), Index()) == "7 7 7.000000 \x07")
print("%d %i %x %o %.1f" % (3.99, True, 255, 8, 2))
print("%c%c%3c|%-3c|" % ("x", 65, "y", "z"))
t = ("n", 5)
print("%s=%d" % t)
