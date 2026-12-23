class CM:
    def __enter__(self):
        return self
    def __exit__(self, t, v, tb):
        print(t is None, t is not None, t == ValueError, t is ValueError)
        if t is not None and issubclass(t, LookupError):
            return True
        return False
def run(e):
    try:
        with CM():
            if e == 1: raise ValueError("a")
            if e == 2: raise KeyError("a")
            if e == 3: raise IndexError("a")
        print("ok")
    except Exception as x:
        print("out", x)
for i in range(4): run(i)
