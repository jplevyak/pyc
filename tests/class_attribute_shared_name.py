# issues/173 item 1: unrelated classes with a field or a method of the counter's name.
class W:
    count = 0
    def __init__(self):
        W.count += 1
class P:
    def __init__(self, count):
        self.count = count
class Q:
    count = "q"
def show(o):
    return o.count
ws = [W(), W(), W()]
print(show(ws[0]), show(P(5)), show(Q()))
p = P(1)
p.count += 5
print(p.count, ws[1].count, "abcabc".count("a"), [1, 1].count(1))
print(Q.count, W.count)
