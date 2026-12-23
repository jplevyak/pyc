def g(t):
    return t is int
print(g(int), g(str), g(float))
d = [int, str, float]
print(d[0] is int, d[1] is int, int in d, bool in d)
for t in d:
    print(t is float, t == str)
class H:
    def __init__(self, kind):
        self.kind = kind
    def make(self, s):
        if self.kind is int:
            return "I" + s
        return "S" + s
print(H(int).make("1"), H(str).make("2"), H(float).kind == float)
def conv(kind=int):
    return kind is int
print(conv(), conv(float), {int: 1}[int] if False else 0)
