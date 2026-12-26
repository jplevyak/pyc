class K(KeyError): pass
d = {1: 2}
try: d[5]
except KeyError as e: print(e, repr(e))
try: {"a": 1}["it's"]
except KeyError as e: print(e, repr(e), str(e) == '"it\'s"')
try: raise KeyError("plain")
except LookupError as e: print(e, repr(e))
print(K("q"), repr(K("q")), str(KeyError()), repr(KeyError()))
try: assert False
except AssertionError as e: print(repr(e), "[" + str(e) + "]")
try: assert False, "why"
except AssertionError as e: print(repr(e))
