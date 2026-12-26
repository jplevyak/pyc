class T:
    def __init__(self, n): self.n = n
    def key(self, w): return len(w) * self.n
    def rev(self, w): return -len(w)
def last(w): return ord(w[-1])
ws = ["pear", "fig", "banana", "kiwi"]
t = T(2)
for k in [t.key, t.rev, last, len]:
    print(sorted(ws, key=k))
for k in [t.key, t.rev, last]:
    print([k(w) for w in ws], list(map(k, ws)))
