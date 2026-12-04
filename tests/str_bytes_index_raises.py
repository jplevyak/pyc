# issues/179: an out-of-range index on a str or bytes raises IndexError.
# pyc read the NUL terminator, or past it.
import sys

i = len(sys.argv)          # 1, so nothing is constant-folded
s = "a"
b = b"a"
try:
    print(repr(s[i]))
except IndexError as e:
    print("str", e)
try:
    print(repr(s[-1 - i]))
except IndexError as e:
    print("str negative", e)
try:
    print(b[i])
except IndexError as e:
    print("bytes", e)
print(repr(s[-1]), b[0], repr("xyz"[i]), b"xyz"[-i])
