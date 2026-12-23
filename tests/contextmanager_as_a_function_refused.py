from contextlib import contextmanager
def f():
    yield 1
g = contextmanager(f)
with g() as x:
    print(x)
