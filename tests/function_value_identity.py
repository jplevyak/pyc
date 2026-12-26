def plain(x): return x + 100
def other(x): return x - 1
print(plain(1.5), plain(2))
fs = [plain, other]
print(plain is fs[0], fs[0] == plain)
d = {plain: 1, other: 2}
print(d[plain], d[other])
