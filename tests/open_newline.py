# open()'s newline, encoding, errors and buffering (issues/207). By default
# "\r\n" and "\r" read as "\n"; pyc returned them unchanged.
import os

p = "open_newline.tmp"
with open(p, "wb") as raw:
    raw.write(b"a\r\nb\rc\nd\r")
print(repr(open(p).read()))
print([l for l in open(p)])
print([l for l in open(p, newline="")])
print([l for l in open(p, newline="\n")])
print([l for l in open(p, newline="\r")])
print([l for l in open(p, newline="\r\n")])
f = open(p, newline=None)
print(repr(f.read(3)), repr(f.readline()), repr(f.read()))
f.close()
f = open(p, "r", -1, "utf-8", "strict", "")
print(repr(f.read(3)), repr(f.readline()), repr(f.read()), f.encoding)
f.close()


def written(nl):
    with open(p, "w", newline=nl) as f:
        n = f.write("x\ny\r\n")
        f.writelines(["p\n", "q"])
    with open(p, "rb") as raw:
        print(n, raw.read())


written("")
written("\n")
written("\r")
written("\r\n")
with open(p, "w", encoding="ascii") as f:
    f.write("k\n")
print(open(p, encoding="UTF-8").read())
try:
    open(p, newline="z")
except ValueError as e:
    print("ValueError:", e)
os.remove(p)
