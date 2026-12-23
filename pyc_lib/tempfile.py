# pyc shim for the standard `tempfile` module, POSIX only (issues/207):
# mkstemp, mkdtemp, mktemp, gettempdir, gettempprefix, tempdir, TMP_MAX,
# NamedTemporaryFile, TemporaryFile and TemporaryDirectory.
#
# A file is binary or text by its mode, and pyc must know which at compile
# time, so the frontend sends a call whose `mode` is a literal without a "b"
# to the _text function here (python_ifa_dataclass.cc). Any other mode must
# be a binary one, or the call raises.
#
# CPython deletes a NamedTemporaryFile or TemporaryDirectory nobody closed
# when the object is collected. pyc deletes it when the program ends.
#
# Not provided, each a compile error: SpooledTemporaryFile, bytes paths,
# gettempdirb and gettempprefixb. TemporaryFile's `name` is the path the
# file had, where CPython's is its descriptor.

import os
import shutil

TMP_MAX = 10000
template = "tmp"
tempdir = None


def _track(path, add):
    __pyc_c_call__(int, "_CG_temp_track", str, path, int, add)


def _random_name():
    chars = "abcdefghijklmnopqrstuvwxyz0123456789_"
    r = []
    for b in os.urandom(8):
        r.append(chars[b % 37])
    return "".join(r)


def _usable(d):
    for seq in range(100):
        name = os.path.join(d, _random_name())
        try:
            fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            continue
        except OSError:
            return False
        ok = True
        try:
            os.write(fd, b"blat")
        except OSError:
            ok = False
        os.close(fd)
        os.unlink(name)
        return ok
    return False


def _default_tempdir():
    dirs = []
    for envname in ["TMPDIR", "TEMP", "TMP"]:
        d = os.environ.get(envname, "")
        if d:
            dirs.append(d)
    dirs += ["/tmp", "/var/tmp", "/usr/tmp"]
    try:
        dirs.append(os.getcwd())
    except OSError:
        dirs.append(os.curdir)
    for d in dirs:
        if d != os.curdir:
            d = os.path.abspath(d)
        if _usable(d):
            return d
    raise os._with(FileNotFoundError("[Errno 2] No usable temporary directory found in " + repr(dirs)), 2, None, None)


def gettempprefix():
    return template


def gettempdir():
    global tempdir
    if tempdir is None:
        tempdir = _default_tempdir()
    return tempdir


def _dir(d):
    if d is None:
        return gettempdir()
    return os.fspath(d)


def mkstemp(suffix=None, prefix=None, dir=None, text=False):
    d = os.path.abspath(_dir(dir))
    pre = template if prefix is None else prefix
    suf = "" if suffix is None else suffix
    for seq in range(TMP_MAX):
        name = os.path.join(d, pre + _random_name() + suf)
        try:
            fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            continue  # try again
        return fd, name
    raise os._with(FileExistsError("[Errno 17] No usable temporary file name found"), 17, None, None)


def mkdtemp(suffix=None, prefix=None, dir=None):
    d = _dir(dir)
    pre = template if prefix is None else prefix
    suf = "" if suffix is None else suffix
    for seq in range(TMP_MAX):
        name = os.path.join(d, pre + _random_name() + suf)
        try:
            os.mkdir(name, 0o700)
        except FileExistsError:
            continue  # try again
        return os.path.abspath(name)
    raise os._with(FileExistsError("[Errno 17] No usable temporary directory name found"), 17, None, None)


def mktemp(suffix="", prefix=template, dir=None):
    d = _dir(dir)
    for seq in range(TMP_MAX):
        name = os.path.join(d, prefix + _random_name() + suffix)
        if not os.path.lexists(name):
            return name
    raise os._with(FileExistsError("[Errno 17] No usable temporary filename found"), 17, None, None)


class _TemporaryFileWrapper:
    def __init__(self, file, name, delete, delete_on_close):
        self.file = file
        self.name = name
        self.delete = delete
        self._delete_on_close = delete_on_close
        self._gone = not delete
        if delete:
            _track(name, 1)

    def _cleanup(self):
        if not self._gone:
            self._gone = True
            _track(self.name, 0)
            os.unlink(self.name)

    def close(self):
        if not self.file.closed:
            self.file.close()
            if self._delete_on_close:
                self._cleanup()

    def __enter__(self):
        return self

    def __exit__(self, exc, value, tb):
        if not self.file.closed:
            self.file.close()
        self._cleanup()
        return False

    @property
    def closed(self):
        return self.file.closed

    @property
    def mode(self):
        return self.file.mode

    def __iter__(self):
        return iter(self.file)

    def read(self, size=-1):
        return self.file.read(size)

    def readline(self):
        return self.file.readline()

    def readlines(self):
        return self.file.readlines()

    def write(self, data):
        return self.file.write(data)

    def writelines(self, lines):
        self.file.writelines(lines)

    def flush(self):
        self.file.flush()

    def seek(self, offset, whence=0):
        return self.file.seek(offset, whence)

    def tell(self):
        return self.file.tell()


# A class for each kind of file, so that a program using both keeps the
# types of what they read apart.
class _TextFileWrapper(_TemporaryFileWrapper):
    pass


class _BinaryFileWrapper(_TemporaryFileWrapper):
    pass


# mkstemp makes the file, and the mode only says how to open it: "w" does
# not truncate anything and "x" would refuse the file just made.
def _create(mode, suffix, prefix, dir):
    if "x" in mode:
        raise NotImplementedError("pyc: a temporary file in an 'x' mode (issues/207)")
    return mkstemp(suffix, prefix, dir)


def _check_binary(mode):
    if "b" not in mode:
        raise NotImplementedError("pyc: a temporary file in text mode takes the mode as a literal only (issues/207)")


def NamedTemporaryFile(mode="w+b", buffering=-1, encoding=None, newline=None, suffix=None, prefix=None, dir=None,
                       delete=True, *, errors=None, delete_on_close=True):
    _check_binary(mode)
    fd, name = _create(mode, suffix, prefix, dir)
    return _BinaryFileWrapper(_named(os._fdopen_binary(fd, mode), name), name, delete, delete_on_close)


def _NamedTemporaryFile_text(mode="w+b", buffering=-1, encoding=None, newline=None, suffix=None, prefix=None,
                             dir=None, delete=True, *, errors=None, delete_on_close=True):
    fd, name = _create(mode, suffix, prefix, dir)
    os.close(fd)
    return _TextFileWrapper(open(name, mode, buffering, encoding, errors, newline), name, delete, delete_on_close)


def TemporaryFile(mode="w+b", buffering=-1, encoding=None, newline=None, suffix=None, prefix=None, dir=None, *,
                  errors=None):
    _check_binary(mode)
    fd, name = _create(mode, suffix, prefix, dir)
    os.unlink(name)
    return _named(os._fdopen_binary(fd, mode), name)


def _TemporaryFile_text(mode="w+b", buffering=-1, encoding=None, newline=None, suffix=None, prefix=None, dir=None, *,
                        errors=None):
    fd, name = _create(mode, suffix, prefix, dir)
    os.close(fd)
    f = open(name, mode, buffering, encoding, errors, newline)
    os.unlink(name)
    return f


def _named(f, name):
    f.name = name
    return f


# Every directory below `path` made removable: what CPython's cleanup does
# to a directory it was refused.
def _reset_permissions(path):
    os.chmod(path, 0o700)
    for n in os.listdir(path):
        full = os.path.join(path, n)
        if os.path.isdir(full) and not os.path.islink(full):
            _reset_permissions(full)


class TemporaryDirectory:
    def __init__(self, suffix=None, prefix=None, dir=None, ignore_cleanup_errors=False, *, delete=True):
        self.name = mkdtemp(suffix, prefix, dir)
        self._ignore_cleanup_errors = ignore_cleanup_errors
        self._delete = delete
        if delete:
            _track(self.name, 1)

    def __repr__(self):
        return "<TemporaryDirectory " + repr(self.name) + ">"

    def __enter__(self):
        return self.name

    def __exit__(self, exc, value, tb):
        if self._delete:
            self.cleanup()
        return False

    def cleanup(self):
        _track(self.name, 0)
        if not os.path.lexists(self.name):
            return
        try:
            shutil.rmtree(self.name)
        except PermissionError:
            try:
                _reset_permissions(self.name)
            except OSError:
                pass
            shutil.rmtree(self.name, ignore_errors=self._ignore_cleanup_errors)
        except OSError:
            if not self._ignore_cleanup_errors:
                raise
