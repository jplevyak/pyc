import sys
print(repr(StopIteration(3)), repr(StopIteration()))
try: sys.exit(3)
except SystemExit as e: print(repr(e), e.code)
class Err(Exception):
    def __init__(self, msg, code):
        Exception.__init__(self, msg)
        self.code = code
try: raise Err("m", 4)
except Err as e: print(e, repr(e), e.code)
errs = []
for w in ("a", ""):
    errs.append(ValueError(w))
print(errs, ValueError(""), repr(ValueError("")))
