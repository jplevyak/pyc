from fractions import Fraction as F
def t(f):
    try:
        print(f())
    except ZeroDivisionError as e: print("Z", e)
    except ValueError as e: print("V", e)
    except TypeError as e: print("T", e)
t(lambda: F(1, 0)); t(lambda: F(1, 2) / 0); t(lambda: F(3, 7) / F(0)); t(lambda: F(0) ** -2)
for s in ["", "a", "1/", "/2", "1.2.3", "1e", "1__0", "_1", ".", "1/2/3", "1 /2", "1/-2", "--1", "1.5/2", "1/0"]:
    t(lambda: F(s))
for spec in [".2f", ".0f", "f", "10.3f", "<10.3f", "*^12.1f", "+.2f", " .2f", "010.2f", ",.2f", "_.1f", ".1%", "=+12.3f", "012,.2f", ".25f"]:
    print(spec, format(F(12345, 8), spec), format(F(-2, 3), spec), format(F(1, 8), spec), format(F(5, 2), spec), format(F(999999, 1000), spec))
print(f"{F(1, 3)} {F(1, 3):.3f} {F(1, 3)!r}")
