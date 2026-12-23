# issues/207: tempfile, os.fdopen and stat. A file is text or binary by the
# literal mode of the call that makes it.
import os, tempfile, stat, errno
from tempfile import NamedTemporaryFile, TemporaryDirectory as TD, mkstemp
print(tempfile.gettempprefix(), os.path.isdir(tempfile.gettempdir()), tempfile.gettempdir() == tempfile.gettempdir())
fd, name = mkstemp(suffix=".txt", prefix="pre-")
b = os.path.basename(name)
print(b[:4], b[-4:], len(b), oct(os.stat(name).st_mode), os.path.dirname(name) == tempfile.gettempdir())
with os.fdopen(fd, "w") as f:
    f.write("abc\n")
print(open(name).read()); os.remove(name)
fd, name = tempfile.mkstemp()
with os.fdopen(fd, mode="wb") as fb:
    fb.write(b"\x00\xff")
print(open(name, "rb").read()); os.unlink(name)
with tempfile.NamedTemporaryFile() as nb:
    print(nb.write(b"bin\n\xfe"), nb.seek(0), nb.read(), os.path.exists(nb.name), nb.mode)
    keep = nb.name
print(os.path.exists(keep), nb.closed)
with NamedTemporaryFile("w+", suffix=".py", delete=False) as g:
    g.write("one\ntwo\n"); g.flush(); g.seek(0)
    print([l for l in g], os.path.exists(g.name))
print(os.path.exists(g.name), g.name.endswith(".py")); os.unlink(g.name)
h = tempfile.NamedTemporaryFile(mode="w", delete_on_close=False)
h.write("x"); h.close(); print(os.path.exists(h.name)); os.unlink(h.name)
with tempfile.TemporaryFile() as t:
    t.write(b"q"); t.seek(0); print(t.read())
with tempfile.TemporaryFile("w+") as t2:
    t2.write("q2"); t2.seek(0); print(t2.read())
with TD(prefix="dd") as d:
    os.makedirs(os.path.join(d, "a/b")); open(d + "/a/f", "w").close()
    os.chmod(d + "/a", 0o500)
    print(os.path.isdir(d), os.path.basename(d)[:2], oct(os.stat(d).st_mode))
print(os.path.exists(d))
td = tempfile.TemporaryDirectory(); print(repr(td) == "<TemporaryDirectory %r>" % td.name); td.cleanup(); print(os.path.exists(td.name))
try:
    tempfile.mkdtemp(dir="/nope")
except FileNotFoundError as e:
    print(e.errno == errno.ENOENT, e.filename[:9])
m = tempfile.mktemp(); print(os.path.exists(m))
for md in [0o100644, 0o104755, 0o104655, 0o41777, 0o41776, 0o120777, 0o020620, 0o010600, 0o140700, 0o060660, 0o2070, 0]:
    print(stat.filemode(md), stat.S_ISDIR(md), stat.S_ISREG(md), stat.S_IMODE(md))
# Left for the end of the program: a file never closed and a directory never
# cleaned up are deleted there.
left = tempfile.NamedTemporaryFile("w", prefix="pyc-left")
left.write("x")
leftd = tempfile.TemporaryDirectory(prefix="pyc-left")
open(leftd.name + "/f", "w").close()
