# issues/274
def b(v):
    match v:
        case bool(x): return "bool " + str(x)
        case int(n) if n > 5: return "big " + str(n)
        case int() as n: return "int " + str(n)
        case float(f): return "float " + str(f)
        case str() as t: return "str " + t
        case _: return "?"
print(b(True), b(9), b(2), b(1.5), b("s"))
def d(m):
    match m:
        case {"k": (1 | 2) as k, "z": z as y}: return k + y
        case {"k": k}: return k * 100
        case _: return 0
print(d({"k": 2, "z": 5}), d({"k": 3, "z": 5}), d({"q": 1}))
def o(v):
    match v:
        case 1 | 2: return "12"
        case 3 | _ : return "any"
print(o(1), o(3), o(4))
def u(v):
    a = "kept"
    match v:
        case [a, 1] | [a, 2] if a != "no": return "in " + a
        case _: return "out " + a
def w(v):
    a = 0
    match v:
        case [a, 1] | [2, a] if a != 5: return "in " + str(a)
        case _: return "out " + str(a)
print(w([3, 1]), w([2, 4]), w([5, 1]), w([9, 9]))
case = 3
match = 4
print(case + match)
