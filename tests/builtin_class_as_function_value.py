# issues/269: a builtin class called through a value.
print(list(map(str, [1, 2])))
print(sorted([3, 20, 1], key=str))
f = str
print(f(3), f("a"), f(1.5), f(None), f([1]))
print(list(map(bool, ["1", ""])), list(map(bool, [2, 0])), list(map(bool, [[], [1]])))
print(list(map(list, ["ab", "c"])))
print(list(map(tuple, ["ab", "c"])), list(map(tuple, [[1, 2]])))
print(list(map(set, [[1, 1], [2]])))
print(list(map(dict, [[(1, 2)], [(3, 4)]])))
print(list(map(bytes, [[1], [2, 3]])))
class P:
    def __init__(self, n): self.n = n
    def __str__(self): return "P" + str(self.n)
    def __bool__(self): return self.n > 1
print(list(map(str, [P(1), P(2)])), list(map(bool, [P(1), P(2)])))
