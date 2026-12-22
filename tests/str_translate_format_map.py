# issues/207: str.maketrans, translate and format_map. A static method of a
# builtin that is not a record (`str.maketrans`) resolves through the class.
s = "Hello World foo"
t = str.maketrans("lo", "01")
print(t, s.translate(t), s.translate({108: "LL", 111: ""}))
print("a-b-c".translate({45: None}))
try:
    str.maketrans("a", "bc")
except ValueError as e:
    print(e)
fmt = "{a}-{b:>4}|{a!r}{{}}"
print(fmt.format_map({"a": "x", "b": "yy"}), "{n:03d}".format_map({"n": 7}))
try:
    fmt.format_map({"a": "x"})
except KeyError as e:
    print("KeyError", e)
# errors, for a format string that is not a literal
bad = ["}", "{", "{0", "{a{b}", "{0!x}", "{0!rq}", "{5}", "{name}"]
for f in bad:
    try:
        print(f.format("v"))
    except ValueError as err:
        print("ValueError", err)
    except IndexError as err:
        print("IndexError", err)
    except KeyError as err:
        print("KeyError", err)
for f in ["{", "{0}", "{a!x}", "{zz}", "{a", "{}"]:
    try:
        print(f.format_map({"a": "v"}))
    except ValueError as err:
        print("ValueError", err)
    except KeyError as err:
        print("KeyError", err)
