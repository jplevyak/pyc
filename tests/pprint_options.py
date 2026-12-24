# pprint: depth, indent, streams, errors and recursion (issues/207).
from pprint import pp, pprint, pformat, saferepr, isreadable, isrecursive, PrettyPrinter
import io
n = {"a": {"b": {"c": 1}}} 
pprint(n, depth=1)
pprint(n, depth=2)
pprint((1, (2, (3, (4, 5)))), depth=2)
pprint([[1, 2], [3]], depth=1)
print(saferepr({"b": 1, "a": 2}), isreadable([1, 2]), isrecursive([1]))
class P:
    pass
print(isreadable(P()), isreadable([P()]))
s = io.StringIO()
pprint([1, 2], stream=s)
p = PrettyPrinter(width=10, stream=s, indent=2)
p.pprint([100, 200, 300])
print(s.getvalue())
print(p.pformat({"x": [1000, 2000]}), p.isreadable(3), p.isrecursive("a"))
for w in (0,):
    try:
        PrettyPrinter(width=w)
    except ValueError as e:
        print(e)
try:
    pformat(1, indent=-1)
except ValueError as e:
    print(e)
try:
    pformat(1, depth=0)
except ValueError as e:
    print(e)
l = []
l.append(l)
print(isrecursive(l), isreadable(l))
print(saferepr(l).startswith("[<Recursion on list with id="))
print(pformat(l).startswith("[<Recursion on list with id="))
