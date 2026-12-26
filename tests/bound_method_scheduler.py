# issues/255: bound methods of several classes queued and called later.
class A:
    def __init__(self, v): self.v = v
    def step(self, a, b=1): return self.v + a * b
class B(A):
    def step(self, a, b=2): return self.v - a * b
class Sched:
    def __init__(self): self.q = []
    def add(self, t, f): self.q.append((t, f))
    def run(self):
        tot = 0
        for t, f in sorted(self.q, key=lambda p: p[0]):
            tot += f(t)
            print(t, f(t), f(t, 3), tot)
s = Sched()
s.add(3, A(10).step); s.add(1, B(20).step); s.add(2, A(30).step)
s.run()
def compose(f, g): return lambda x: f(g(x))
print(compose(A(1).step, B(2).step)(5))
