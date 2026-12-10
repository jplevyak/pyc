# str.format (issues/196). A literal format string is lowered at compile
# time, each argument keeping its own type; any other receiver goes through
# the run-time method, whose arguments share one type.
class P:
    def __init__(self, x):
        self.x = x

    def __str__(self):
        return "P(%d)" % self.x

    def __repr__(self):
        return "<P %d>" % self.x


print("{} and {}".format("a", 2))
print("{1}-{0}-{1}".format("x", 3.5))
print("{name}={val:>6.2f}|{name!r}".format(name="pi", val=3.14159))
print("{{literal}} {} {{".format(P(4)))
print("{!r} {!s} {:5}|".format(P(1), P(2), "ab"))
print("\r>> {} [{}] {:.0f}% ".format("mod", "ok", 99.6))
print("__ss_{}_{}".format("a", 7), "{}".format(None), "".format(1), "x".format())
print("{0:x} {0:o} {0:08b} {1:,}".format(255, 1234567))
print("one " "{}" " joined".format("frag"))

fmt = "{}%(levelname)s{} - %(message)s"
print(fmt.format("<", ">"))
tmpl = "{1}{0}{1}"
print(tmpl.format("a", "b"))
print("{:>4}|{!r}".format("z", "q") == "{:>4}|{!r}".format(*("z", "q")))
for bad in ("{", "}", "{0}{}", "{5}", "{k}", "{0!x}", "{0"):
    try:
        print(bad.format("v"))
    except ValueError as e:
        print("ValueError", e)
    except IndexError as e:
        print("IndexError", e)
    except KeyError as e:
        print("KeyError", e)
