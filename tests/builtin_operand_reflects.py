class P:
    def __init__(self, x):
        self.x = x
    def __eq__(self, o):
        return self.x == o
    def __hash__(self):
        return 1
class Q:
    pass
q = Q()
print(5 == P(5), 5 != P(5), 5 == q, 5 != q, 2.5 == P(2.5), True == P(True), b"a" == P(b"a"))
print([1] == P([1]), (1, 2) == P((1, 2)), {1: 2} == P({1: 2}), {1} == P({1}), [1] != P([2]))
print("a" == P("a"), "a" != P("b"), "a" == q, [1] == q, (1,) == q)
print(5 in [P(5)], P(5) in [5], [P(1), P(2)].index(P(P(2))) if False else 0)
print(1 == 1, "a" == "b", [1, 2] == [1, 2], (1, "a") == (1, "a"), {1: 2} == {1: 3}, 1 == 1.0, 1 == "a")
class R:
    def __radd__(self, o):
        return "radd"
    def __rmul__(self, o):
        return "rmul"
print("a" + R(), [1] + R(), (1,) + R(), b"x" + R(), 3 + R(), 2.5 * R(), "ab" * R(), [1] * R())
s = "z"
print(s + "y", s * 3, [1] + [2], (1,) + (2,), [0] * 2)
