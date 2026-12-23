from contextlib import contextmanager
class DB:
    def __init__(self): self.log = []
    @contextmanager
    def transaction(self, n):
        self.log.append("begin %d" % n)
        try:
            yield self
        except Exception:
            self.log.append("rollback")
            raise
        else:
            self.log.append("commit")
d = DB()
with d.transaction(1) as t:
    t.log.append("work")
try:
    with d.transaction(2):
        raise KeyError("x")
except KeyError:
    d.log.append("seen")
print(d.log)
@contextmanager
def nest(n):
    with d.transaction(n) as z:
        yield n
with nest(4) as k, nest(5) as j:
    print(k, j)
print(d.log)
