def plain(x): return x + 100
def other(x): return x - 1
def use(fs, v):
    out = []
    for f in fs: out.append(f(v))
    return out
print(plain(1.5))
fs = [plain, other]
print(use(fs, 2))
print(use(fs, 2.5))
print(plain(2.5))
print(plain is fs[0], fs[0] == plain)
