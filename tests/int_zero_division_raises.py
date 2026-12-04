# issues/175: an int // or % by zero raises ZeroDivisionError, as CPython's,
# and the raise reaches the handler around the operator. It used to trap in
# C (SIGFPE). Covers the binary operator, the augmented assignment (whose
# __ifloordiv__ / __imod__ call the raising method), an int by a float zero,
# and that floor semantics are unchanged for a non-zero divisor.
import sys

d = len(sys.argv) - 1
f = d * 1.0
for e in ["//", "%", "//=", "%=", "// 0.0", "% 0.0"]:
    try:
        if e == "//":
            print(7 // d)
        elif e == "%":
            print(7 % d)
        elif e == "//=":
            x = 7
            x //= d
            print(x)
        elif e == "%=":
            x = 7
            x %= d
            print(x)
        elif e == "// 0.0":
            print(7 // f)
        else:
            print(7 % f)
    except ZeroDivisionError as err:
        print(e, "->", err)
print(-7 // 2, -7 % 2, 7 % -2, 7 // -2)
