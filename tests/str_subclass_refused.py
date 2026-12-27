# issues/221, 269: refused, since the instance would be a plain one.
class S(str):
    def __len__(self): return 9
    def __str__(self): return "mine"
x = S("ab")
print(len(x), str(x))
