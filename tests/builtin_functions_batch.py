# issues/207: arguments and builtin functions pyc did not have.
print(list(enumerate("ab", 1)), list(enumerate([5, 6], start=10)), list(enumerate([7])))
for i, c in enumerate("xy", 3):
    print(i, c)
print(min([], default=3), max([], default=-1), min([4, 2], default=9), max([1, 5], key=lambda x: -x, default=0))
print(max([], key=len, default="none"), min([], default=None))
try:
    min([])
except ValueError as e:
    print(e)
print(list(zip([1, 2], "ab", [0.5, 1.5])), list(zip([1, 2, 3], [4, 5], "xyz", [True, False, True])))
print(list(zip([1], [2], strict=True)), list(zip([1, 2], ["a"], [3.0, 4.0])))
for x, y in [([1, 2], [1]), ([1], [1, 2])]:
    try:
        print(list(zip(x, y, strict=True)))
    except ValueError as e:
        print(e)
try:
    print(list(zip([1], [2], [3, 4], strict=True)))
except ValueError as e:
    print(e)
data = [1, 2, 0, 4]
print(list(iter(lambda: data.pop(0), 0)), data)
words = ["a", "b", "end", "c"]
for w in iter(lambda: words.pop(0), "end"):
    print(w, end=" ")
print(words)
it = iter([1, 2])
print(next(it), next(it))
print(format(3.14159, ".2f"), format(255, "#x"), format(1234567, ","), format("a", ">3"), format(5), format("s"))
print(ascii("é"), ascii("a世\U0001f600'"), ascii(["ü"]), ascii("plain"), "%a" % "é", f"{'é'!a}")
print(chr(233) == "\xe9", ascii(3.5))
# a callable that raises ends iter(f, sentinel) with its exception
def pull(l):
    if not l:
        raise ValueError("ran dry")
    return l.pop()
src = [1, 2]
try:
    for v in iter(lambda: pull(src), -1):
        print(v)
    print("not reached")
except ValueError as err:
    print(err)
class NoRepr:
    def __repr__(self):
        raise TypeError("no repr")
try:
    print(ascii(NoRepr()))
except TypeError as err:
    print(err)
# four or more values: the fourth was taken as `key`
print(min(4, 3, 2, 1), max(1, 5, 3, 9, 4), min("d", "c", "a", "b"), max(1.5, 0.5, 2.5, 2.0))
print(min(3, -4, 2, key=abs), max(1, -5, 3, 4, key=lambda x: x * x), min(5, 2, 9))
