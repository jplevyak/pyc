class R:
    def __init__(self, n): self.n = n
    def __enter__(self):
        print("in", self.n)
        return self.n
    def __exit__(self, t, v, tb):
        print("out", self.n, t is None or t.__name__)
        return t is not None and issubclass(t, KeyError)
def g():
    with R(1) as a:
        yield a
    print("after with")
    with R(2) as b:
        yield b
    yield 3
it = g()
print(next(it))
print(it.throw(KeyError("z")))
it.close()
for v in g(): print(v)
