import io, sys
from contextlib import redirect_stdout, redirect_stderr, contextmanager
buf = io.StringIO()
with redirect_stdout(buf):
    print("captured", 1, 2, sep=",")
    print("more", end="!")
    sys.stdout.write("direct")
print(repr(buf.getvalue()))
with redirect_stdout(io.StringIO()) as f:
    with redirect_stdout(io.StringIO()) as g:
        print("inner")
    print("outer")
print([f.getvalue(), g.getvalue()])
err = io.StringIO()
with redirect_stderr(err):
    print("to err", file=sys.stderr)
print(repr(err.getvalue()))
def helper():
    print("in helper")
with redirect_stdout(buf):
    helper()
print(buf.getvalue().endswith("in helper\n"))
@contextmanager
def capture():
    out = io.StringIO()
    old = sys.stdout
    sys.stdout = out
    try:
        yield out
    finally:
        sys.stdout = old
with capture() as cc:
    print("cap")
print(repr(cc.getvalue()))
try:
    with redirect_stdout(buf):
        raise ValueError("x")
except ValueError as e:
    print("back", e)
