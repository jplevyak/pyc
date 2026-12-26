class B:
    def g(self, x): return x + 1
    def h(self, x):
        if x > 2: raise ValueError("big")
        return x
def plain(x): return -x
for f in [B().g, B().h, plain]:
    for v in [1, 5]:
        try: print(f(v))
        except ValueError as e: print("err", e)
