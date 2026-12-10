# issues/183: `x + 5` with x {None, int} must raise TypeError when x is None,
# or be refused. pyc compiled it in every mode and read None as 0.
#
# issues/048 (2026-12-10): {None, int} is now an int and a None flag, so the
# call to int.__add__ tests the flag first and raises CPython's TypeError.
# KNOWN until ifa/165 residual 1: that check exits instead of raising, so
# `except TypeError` does not catch it yet (.known_issue).
import sys
x = None if len(sys.argv) > 5 else 1
y = 1 if len(sys.argv) > 5 else None
print(x + 5)
try:
    print(y + 5)
except TypeError:
    print("TypeError")
