# ifa/218: the VALUE of an `and` / `or` whose operands are different numeric
# types. The permissive coercion widens the result (bool -> int -> float,
# {None, int} -> {None, float}); the LLVM backend's shared phi slot took the
# first member's type, so `5` stored in an i1 slot printed -1 and `2.5` in an
# {i64, i8} slot printed 2.0, and the C backend could not convert
# _CG_opt<int64> to _CG_opt<float64>. Every print here is CPython-identical
# (the arithmetic absorbs the bool-vs-int and int-vs-float difference).
def f(n):
    return None if n < 0 else n


def main():
    tot = 0
    for n in [4, -1, 7]:
        g = f(n)
        v = g is not None and g + 1
        tot += v
        print(v + 0)
    print(tot)
    for n in [4, -1]:
        g = f(n)
        w = g is not None and g * 1.5
        print(w + 0.0)
        u = (g or 0) or 2.5
        print(u + 0.0)


main()
g = f(4)
print((g is not None and g + 1) + 0)
