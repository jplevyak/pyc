# issues/175 step 3 and issues/179: a tuple is immutable, and an index out
# of range raises on a tuple and a bytearray, read and store (a list does
# not yet: issues/218). A negative constant
# index on a heterogeneous tuple picks its field (FA did not normalize it).
import sys

i = len(sys.argv)          # 1, so nothing is constant-folded
t = (1, 2)
u = ("a", 2.5, 3)
print(t[0], t[-1], u[0], u[1], u[-1], u[-3])
a, b = t
print(a + b)
try:
    print(t[i + 1])
except IndexError as e:
    print("IndexError", e)
try:
    print(t[-3])
except IndexError as e:
    print("IndexError", e)
try:
    t[0] = 5
    print("stored", t)
except TypeError as e:
    print("TypeError", e)
print(t)

l = [1, 2]
l[-1] = 7                  # list stores are not bounds-checked yet (issues/218)
print(l)

ba = bytearray(b"ab")
try:
    print(ba[i + 1])
except IndexError as e:
    print("IndexError", e)
try:
    ba[-3] = 1
except IndexError as e:
    print("IndexError", e)
ba[-1] = 99
print(ba[0], ba[1])
