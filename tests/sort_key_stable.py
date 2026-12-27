# issues/271: sort, min and max call key once per element, in order.
class P:
    def __init__(self, a, b): self.a, self.b = a, b
xs = [(i * 7919) % 101 for i in range(500)]
ps = [P(x % 10, i) for i, x in enumerate(xs)]
for rev in (False, True):
    q = sorted(ps, key=lambda p: p.a, reverse=rev)
    print([(p.a, p.b) for p in q][:40], all(q[i].a != q[i+1].a or q[i].b < q[i+1].b for i in range(499)))
    print(sorted(xs, key=lambda x: (x % 7, -x), reverse=rev)[:30])
    print(sorted(xs, reverse=rev)[:30])
print(sorted(["bb", "a", "ccc"], key=len), sorted([3, 20, 1], key=str), sorted({2: "x", 1: "y"}.items(), key=lambda kv: kv[1]))
