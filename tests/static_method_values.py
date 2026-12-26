class A:
    @staticmethod
    def g(x): return x + 1
    def __init__(self, f): 
        self.f = f
    def call(self, x): return self.f(x) + self.g(x)
print(A(A.g).call(1))
a = A(lambda x: x * 3)
print(a.call(5))
fs = [a.g, A.g, a.call]
print([f(2) for f in fs])
m = {"g": a.g, "c": a.call}
print(m["g"](1), m["c"](1))
print(list(map(a.g, [1, 2])), sorted([3, 1, 2], key=a.g))
