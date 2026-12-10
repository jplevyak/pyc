s = "a.b.c"
print(s.rsplit(".", 1))
print(s.rsplit("."))
print("x y  z ".rsplit())
print("  x y  z ".rsplit(None, 1))
print("a,b,c".rsplit(",", 0))
print("abc".rsplit("."))
print("aaa".rsplit("aa"))
print("".rsplit())
print("".rsplit(","))
try:
    "a".rsplit("")
except ValueError as e:
    print("ValueError", e)
