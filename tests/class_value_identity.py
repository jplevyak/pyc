# issues/219: a class used as a value is a run-time object. Every class
# value was NULL before, so `c is A` held for any two classes (a silent
# wrong answer), and a single class compared by identity did not compile.
import sys

class A:
    pass

class B:
    pass

c = A
print(c is A, c is B, c is not B)
d = A if len(sys.argv) > 5 else B
print(d is A, d is B)
pick = [A, B, A]
print([k is A for k in pick])
