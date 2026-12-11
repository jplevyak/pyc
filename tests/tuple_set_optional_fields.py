# shedskin's error.py, reduced (issues/196): a set of
# (kind, Optional[str], Optional[int], str) tuples, built by several
# contours of error(), compared for set membership, unpacked, and sorted.
#
# - ifa/217: the tuples are several CreationSets; their {None, int}
#   position is laid out alike in all of them, and the unpack reads it as a
#   field.
# - A {None, str} position compared with `==`: `str.__eq__(self, x)` with x
#   None was taken for the None arm (poly_dispatch_is_nil_receiver asked
#   whether ANY formal was None, not `self`), leaving two None arms.
# - `5 == None` is False: int.__eq__ tests None before its `or` of
#   isinstance tests, which does not narrow.
from typing import Optional

ERRORS: set[tuple[int, Optional[str], Optional[int], str]] = set()


def error(msg: str, filename: Optional[str] = None, line: int = 0, warning: bool = False) -> None:
    kind = 1 if warning else 2
    lineno = None
    if filename and line > 0:
        lineno = line
    ERRORS.add((kind, filename, lineno, msg))


def print_error(error) -> None:
    kind, filename, lineno, msg = error
    result = ""
    if filename:
        result += str(filename) + ":"
        if lineno is not None:
            result += str(lineno) + ":"
        result += " "
    print(("*WARNING* " if kind == 1 else "*ERROR* ") + result + msg)


def by_msg(x):
    return x[3]


error("no line", "a.py")
error("line 3", "a.py", 3, True)
error("line 0 means none here", "b.py", 0)
error("no file")
error("line 12", "a.py", 12)
error("line 12", "a.py", 12)
print(len(ERRORS))
for e in sorted(ERRORS, key=by_msg):
    print_error(e)
x = 5
y = None if len(ERRORS) > 50 else 5
z = None if len(ERRORS) < 50 else 5
print(x == y, y == x, x != y, x == z, z == x, x != z, 2.5 == z, 2.5 != z)
