# issues/207: errno, the attributes of an OSError, and os.chmod, utime,
# urandom and fdopen.
import os, errno, tempfile
work = tempfile.TemporaryDirectory()
tmp = work.name + "/e1.tmp"
print(errno.ENOENT, errno.errorcode[errno.EAGAIN], errno.errorcode[2], errno.EWOULDBLOCK == errno.EAGAIN)
for n in [errno.EPERM, errno.EXDEV, errno.ENOTEMPTY, errno.ETIMEDOUT, errno.ECONNREFUSED, errno.ENOTSUP]:
    print(errno.errorcode[n])
def t(f):
    try:
        f()
    except OSError as e:
        print(type(e).__name__, e.errno, e.strerror, e.filename, e.filename2, str(e))
        if e.errno == errno.ENOENT:
            print("missing")
        if e.errno not in (errno.EEXIST, errno.EACCES):
            print("other")
t(lambda: os.mkdir("/nope/x"))
t(lambda: os.mkdir("/etc"))
t(lambda: os.rename("/nope/a", "/nope/b"))
t(lambda: os.close(999))
t(lambda: os.listdir("/etc/passwd"))
t(lambda: os.chmod("/nope", 0o600))
t(lambda: os.utime("/nope", (1, 2)))
def o():
    open("/nope/z")
def ob():
    open("/etc", "rb")
t(o)
t(ob)
def plain():
    raise OSError("mine")
t(plain)
fd = os.open(tmp, os.O_RDWR | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w+") as f:
    print(f.write("hey\n"))
os.utime(tmp, (100.25, 1700000000.5))
st = os.stat(tmp); print(st.st_atime_ns, st.st_mtime_ns)
os.utime(tmp, ns=(5, -1500000000)); st = os.stat(tmp); print(st.st_atime_ns, st.st_mtime_ns)
os.chmod(tmp, 0o640); print(oct(os.stat(tmp).st_mode))
print(len(os.urandom(300)), os.urandom(8) != os.urandom(8))
os.remove(tmp)
work.cleanup()
