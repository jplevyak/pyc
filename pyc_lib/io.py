# pyc shim for the standard `io` module: StringIO and BytesIO, buffers in
# memory with CPython's positions: a write goes at the position and
# overwrites, a seek past the end is filled with NULs by the next write, and
# iteration, readline and readlines give lines (issues/207). Writes at the
# end, the usual case, are collected and joined when the text is next read,
# so building a buffer is linear.
#
# Positions count bytes of a str, which is UTF-8 here (as len() does).
# Not provided: `open` (the builtin), getbuffer, read1, detach, and the
# abstract base classes.


SEEK_SET = 0
SEEK_CUR = 1
SEEK_END = 2


# StringIO's `newline`, with CPython's default "\n": None reads "\r\n" and
# "\r" as "\n"; "" ends a line at any of the three; "\r" and "\r\n" end a
# line there and turn "\n" into it when written.
class StringIO:
    def __init__(self, initial_value="", newline="\n"):
        if newline is None:
            self._nl = 0
        elif newline == "":
            self._nl = 1
        elif newline == "\n":
            self._nl = 2
        elif newline == "\r":
            self._nl = 3
        elif newline == "\r\n":
            self._nl = 4
        else:
            raise ValueError("illegal newline value: " + repr(newline))
        self.closed = False
        self._buf = ""
        self._pending = []
        self._len = 0
        self._pos = 0
        if initial_value is not None:
            self._buf = self._translated(initial_value)
            self._len = len(self._buf)

    def _translated(self, s):
        if self._nl == 0:
            return s.replace("\r\n", "\n").replace("\r", "\n")
        if self._nl == 3:
            return s.replace("\n", "\r")
        if self._nl == 4:
            return s.replace("\n", "\r\n")
        return s

    def _text(self):
        if len(self._pending) > 0:
            self._buf = self._buf + "".join(self._pending)
            self._pending = []
        return self._buf

    def _check(self):
        if self.closed:
            raise ValueError("I/O operation on closed file")

    def write(self, s):
        self._check()
        n = len(s)
        if n == 0:
            return 0
        t = self._translated(s)
        if self._pos == self._len:
            self._pending.append(t)
            self._len += len(t)
            self._pos = self._len
            return n
        b = self._text()
        if self._pos > self._len:
            b = b + "\0" * (self._pos - self._len)
        self._buf = b[:self._pos] + t + b[self._pos + len(t):]
        self._len = len(self._buf)
        self._pos += len(t)
        return n

    def writelines(self, lines):
        self._check()
        for l in lines:
            self.write(l)

    def read(self, size=-1):
        self._check()
        b = self._text()
        if self._pos >= self._len:
            return ""
        end = self._len
        if size is not None and size >= 0 and self._pos + size < end:
            end = self._pos + size
        r = b[self._pos:end]
        self._pos = end
        return r

    # The end of the line that starts at the position.
    def _line_end(self, b):
        p = self._pos
        if self._nl == 3:
            k = b.find("\r", p)
        elif self._nl == 4:
            k = b.find("\r\n", p)
            if k >= 0:
                k += 1
        else:
            k = b.find("\n", p)
            if self._nl == 1:
                c = b.find("\r", p, k if k >= 0 else self._len)
                if c >= 0 and c + 1 != k:
                    k = c
        if k < 0:
            return self._len
        return k + 1

    def readline(self, size=-1):
        self._check()
        b = self._text()
        if self._pos >= self._len:
            return ""
        end = self._line_end(b)
        if size is not None and size >= 0 and self._pos + size < end:
            end = self._pos + size
        r = b[self._pos:end]
        self._pos = end
        return r

    def readlines(self, hint=-1):
        r = []
        n = 0
        while True:
            l = self.readline()
            if len(l) == 0:
                break
            r.append(l)
            n += len(l)
            if hint is not None and hint > 0 and n >= hint:
                break
        return r

    def __iter__(self):
        self._check()
        return self

    def __next__(self):
        l = self.readline()
        if len(l) == 0:
            raise StopIteration
        return l

    def tell(self):
        self._check()
        return self._pos

    def seek(self, pos, whence=0):
        self._check()
        if whence == 0:
            if pos < 0:
                raise ValueError("Negative seek position " + str(pos))
            self._pos = pos
        elif whence == 1 or whence == 2:
            if pos != 0:
                raise OSError("Can't do nonzero cur-relative seeks")
            if whence == 2:
                self._pos = self._len
        else:
            raise ValueError("Invalid whence (" + str(whence) + ", should be 0, 1 or 2)")
        return self._pos

    def truncate(self, size=None):
        self._check()
        n = self._pos if size is None else size
        if n < 0:
            raise ValueError("Negative size value " + str(n))
        if n < self._len:
            self._buf = self._text()[:n]
            self._len = n
        return n

    def getvalue(self):
        self._check()
        return self._text()

    def readable(self):
        self._check()
        return True

    def writable(self):
        self._check()
        return True

    def seekable(self):
        self._check()
        return True

    def isatty(self):
        self._check()
        return False

    def flush(self):
        self._check()

    def close(self):
        self.closed = True

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, typ, value, tb):
        self.close()
        return False


class BytesIO:
    def __init__(self, initial_bytes=b""):
        self.closed = False
        self._buf = b""
        self._pending = []
        self._len = 0
        self._pos = 0
        if initial_bytes is not None:
            self._buf = bytes(initial_bytes)
            self._len = len(self._buf)

    def _data(self):
        if len(self._pending) > 0:
            self._buf = self._buf + b"".join(self._pending)
            self._pending = []
        return self._buf

    def _check(self):
        if self.closed:
            raise ValueError("I/O operation on closed file.")

    def write(self, s):
        self._check()
        t = bytes(s)
        n = len(t)
        if n == 0:
            return 0
        if self._pos == self._len:
            self._pending.append(t)
            self._len += n
            self._pos = self._len
            return n
        b = self._data()
        if self._pos > self._len:
            b = b + b"\0" * (self._pos - self._len)
        self._buf = b[:self._pos] + t + b[self._pos + n:]
        self._len = len(self._buf)
        self._pos += n
        return n

    def writelines(self, lines):
        self._check()
        for l in lines:
            self.write(l)

    def read(self, size=-1):
        self._check()
        b = self._data()
        if self._pos >= self._len:
            return b""
        end = self._len
        if size is not None and size >= 0 and self._pos + size < end:
            end = self._pos + size
        r = b[self._pos:end]
        self._pos = end
        return r

    def readline(self, size=-1):
        self._check()
        b = self._data()
        if self._pos >= self._len:
            return b""
        k = b.find(b"\n", self._pos)
        end = self._len if k < 0 else k + 1
        if size is not None and size >= 0 and self._pos + size < end:
            end = self._pos + size
        r = b[self._pos:end]
        self._pos = end
        return r

    def readlines(self, hint=-1):
        r = []
        n = 0
        while True:
            l = self.readline()
            if len(l) == 0:
                break
            r.append(l)
            n += len(l)
            if hint is not None and hint > 0 and n >= hint:
                break
        return r

    def __iter__(self):
        self._check()
        return self

    def __next__(self):
        l = self.readline()
        if len(l) == 0:
            raise StopIteration
        return l

    def tell(self):
        self._check()
        return self._pos

    def seek(self, pos, whence=0):
        self._check()
        if whence == 0:
            if pos < 0:
                raise ValueError("negative seek value " + str(pos))
            p = pos
        elif whence == 1:
            p = self._pos + pos
        elif whence == 2:
            p = self._len + pos
        else:
            raise ValueError("invalid whence (" + str(whence) + ", should be 0, 1 or 2)")
        self._pos = p if p > 0 else 0
        return self._pos

    def truncate(self, size=None):
        self._check()
        n = self._pos if size is None else size
        if n < 0:
            raise ValueError("negative size value " + str(n))
        if n < self._len:
            self._buf = self._data()[:n]
            self._len = n
        return n

    def getvalue(self):
        self._check()
        return self._data()

    def readable(self):
        self._check()
        return True

    def writable(self):
        self._check()
        return True

    def seekable(self):
        self._check()
        return True

    def isatty(self):
        self._check()
        return False

    def flush(self):
        self._check()

    def close(self):
        self.closed = True

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, typ, value, tb):
        self.close()
        return False
