from contextlib import contextmanager
@contextmanager
def none():
    if False:
        yield 1
@contextmanager
def two():
    yield 1
    yield 2
@contextmanager
def kw(a, b=2, *, c=3):
    yield a + b + c
try:
    with none():
        print("no")
except RuntimeError as e:
    print(e)
try:
    with two():
        print("in")
except RuntimeError as e:
    print(e)
try:
    with two():
        raise ValueError("q")
except RuntimeError as e:
    print("rt", e)
except ValueError as e:
    print("ve", e)
with kw(1) as x: print(x)
with kw(1, 5) as x: print(x)
with kw(1, b=7, c=0) as x: print(x)
