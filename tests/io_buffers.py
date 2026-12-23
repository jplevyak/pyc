# io.StringIO and io.BytesIO with CPython's positions, line iteration and
# `newline` (issues/207). A write used to append wherever the position was,
# and neither could be iterated.
import io

s = io.StringIO("hello world\nsecond\n")
print(s.write("HE"), s.tell(), repr(s.getvalue()))
print(repr(s.read(3)), repr(s.readline()), repr(s.read()), repr(s.read()))
s.seek(0)
print([l for l in s])
s.seek(22)
s.write("x")
print(repr(s.getvalue()), s.tell())
print(s.truncate(5), repr(s.getvalue()), s.seek(0, 2))

w = io.StringIO()
for i in range(3):
    w.write("line " + str(i) + "\n")
w.writelines(["a\n", "b"])
print(repr(w.getvalue()), w.tell())
w.seek(0)
print(w.readlines(), repr(w.readline(3)))
w.seek(0)
print(repr(w.readline(3)), repr(w.readline()), next(w))

text = "a\r\nb\rc\nd"


def show(b):
    lines = list(b)
    b.write("x\ny\r\nz")
    print(lines, repr(b.getvalue()))


show(io.StringIO(text, newline=None))
show(io.StringIO(text, newline=""))
show(io.StringIO(text, newline="\n"))
show(io.StringIO(text, newline="\r"))
show(io.StringIO(text, newline="\r\n"))
print(list(io.StringIO("\r\r\n\n\r", newline="")))

with io.StringIO("in a with") as c:
    print(c.read(), c.closed)
print(c.closed)
try:
    c.read()
except ValueError as e:
    print("ValueError:", e)
try:
    io.StringIO("x", newline="q")
except ValueError as e:
    print("ValueError:", e)
try:
    s.seek(-1)
except ValueError as e:
    print("ValueError:", e)

b = io.BytesIO(b"\x00\x01\nabc")
print(b.read(2), b.readline(), b.tell(), b.read())
b.seek(-3, 2)
b.write(b"XY")
print(b.getvalue(), b.seek(1), b.seek(2, 1))
b.seek(8)
b.write(bytes([255]))
print(b.getvalue())
print([l for l in io.BytesIO(b"p\nq\r\nr")])
o = io.BytesIO()
print(o.write(b"new"), o.getvalue(), o.truncate(1), o.getvalue())
