# What a with statement passes __exit__, and exceptions from __enter__ and __exit__.
class CM:
    def __init__(self, n):
        self.n = n
    def __enter__(self):
        if self.n == 1:
            raise ValueError("enter")
        return self
    def __exit__(self, t, v, tb):
        if t is None:
            print("commit", v)
        else:
            print("rollback", t.__name__, v)
        if self.n == 2:
            raise IndexError("exit")
        return self.n == 3
def run(n, boom):
    try:
        with CM(n):
            print("body", n)
            if boom:
                raise RuntimeError("body")
        print("after", n)
    except ValueError as e:
        print("caught V", e)
    except RuntimeError as e:
        print("caught R", e)
    except IndexError as e:
        print("caught K", e)
for n in range(4):
    run(n, False)
    run(n, True)
