# pyc shim for the standard `shutil` module, POSIX only (issues/207):
# copyfileobj, copyfile, copymode, copystat, copy, copy2, copytree,
# ignore_patterns, rmtree, move, which, get_terminal_size and the exception
# classes, with CPython's results and errors.
#
# Not provided, each a compile error: the archive functions (make_archive,
# unpack_archive), disk_usage, chown, and rmtree's `onerror`, `onexc` and
# `dir_fd`. copystat copies the mode and the times, not extended attributes.
# copytree's Error carries CPython's list of (source, destination, message)
# as its text.

import os
import fnmatch
import stat


class Error(OSError):
    pass


class SameFileError(Error):
    pass


class SpecialFileError(OSError):
    pass


_COPY_BUFSIZE = 256 * 1024


def copyfileobj(fsrc, fdst, length=0):
    if not length:
        length = _COPY_BUFSIZE
    while True:
        buf = fsrc.read(length)
        if not buf:
            break
        fdst.write(buf)


def _samefile(src, dst):
    try:
        return os.path.samefile(src, dst)
    except OSError:
        return False


def _check_not_fifo(fn):
    try:
        mode = os.stat(fn).st_mode
    except OSError:
        return  # most likely does not exist
    if stat.S_ISFIFO(mode):
        raise SpecialFileError("`%s` is a named pipe" % fn)


def copyfile(src, dst, *, follow_symlinks=True):
    s = os.fspath(src)
    d = os.fspath(dst)
    if _samefile(s, d):
        raise SameFileError("%r and %r are the same file" % (src, dst))
    _check_not_fifo(s)
    _check_not_fifo(d)
    if not follow_symlinks and os.path.islink(s):
        os.symlink(os.readlink(s), d)
        return dst
    fsrc = open(s, "rb")
    try:
        try:
            fdst = open(d, "wb")
        except IsADirectoryError:
            if not os.path.exists(d):
                raise FileNotFoundError("Directory does not exist: " + d)
            raise
        try:
            copyfileobj(fsrc, fdst)
        finally:
            fdst.close()
    finally:
        fsrc.close()
    return dst


def copymode(src, dst, *, follow_symlinks=True):
    if not follow_symlinks and os.path.islink(src) and os.path.islink(dst):
        return  # no lchmod
    os.chmod(dst, os.stat(src).st_mode & 0o7777)


def copystat(src, dst, *, follow_symlinks=True):
    link = not follow_symlinks and os.path.islink(src) and os.path.islink(dst)
    st = os.stat(src, follow_symlinks=not link)
    os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns), follow_symlinks=not link)
    if not link:
        os.chmod(dst, st.st_mode & 0o7777)


# A path to put `src`'s copy at: inside `dst` when that is a directory.
def _target(src, dst):
    if os.path.isdir(dst):
        return os.path.join(dst, os.path.basename(src))
    return os.fspath(dst)


def copy(src, dst, *, follow_symlinks=True):
    d = _target(src, dst)
    copyfile(src, d, follow_symlinks=follow_symlinks)
    copymode(src, d, follow_symlinks=follow_symlinks)
    return d


def copy2(src, dst, *, follow_symlinks=True):
    d = _target(src, dst)
    copyfile(src, d, follow_symlinks=follow_symlinks)
    copystat(src, d, follow_symlinks=follow_symlinks)
    return d


class _IgnorePatterns:
    def __init__(self, patterns):
        self.patterns = patterns

    def __call__(self, path, names):
        ignored = set()
        for pattern in self.patterns:
            for n in fnmatch.filter(names, pattern):
                ignored.add(n)
        return ignored


def ignore_patterns(*patterns):
    return _IgnorePatterns(list(patterns))


def copytree(src, dst, symlinks=False, ignore=None, copy_function=copy2, ignore_dangling_symlinks=False,
             dirs_exist_ok=False):
    errors = []
    _copytree(os.fspath(src), os.fspath(dst), symlinks, ignore, copy_function, ignore_dangling_symlinks,
              dirs_exist_ok, errors)
    if errors:
        raise Error(repr(errors))
    return dst


# CPython raises an Error per directory and joins the lists on the way out;
# here one list is passed down. A directory that cannot be read or made is
# an OSError the level above records, as there.
def _copytree(src, dst, symlinks, ignore, copy_function, ignore_dangling_symlinks, dirs_exist_ok, errors):
    names = os.listdir(src)
    if ignore is None:
        ignored = set()
    else:
        ignored = set(ignore(src, names))
    os.makedirs(dst, exist_ok=dirs_exist_ok)
    for name in names:
        if name in ignored:
            continue
        srcname = os.path.join(src, name)
        dstname = os.path.join(dst, name)
        try:
            if os.path.islink(srcname) and symlinks:
                os.symlink(os.readlink(srcname), dstname)
                copystat(srcname, dstname, follow_symlinks=False)
            elif os.path.islink(srcname) and ignore_dangling_symlinks and not os.path.exists(os.readlink(srcname)):
                continue  # CPython tests the link's text, from the current directory
            elif os.path.isdir(srcname):
                _copytree(srcname, dstname, symlinks, ignore, copy_function, ignore_dangling_symlinks,
                          dirs_exist_ok, errors)
            else:
                copy_function(srcname, dstname)
        except OSError as why:
            errors.append((srcname, dstname, str(why)))
    try:
        copystat(src, dst)
    except OSError as why:
        errors.append((src, dst, str(why)))


def rmtree(path, ignore_errors=False):
    path = os.fspath(path)
    try:
        if os.path.islink(path):
            # symlinks to directories are forbidden, see CPython's bpo-1669
            raise OSError("Cannot call rmtree on a symbolic link")
        mode = os.lstat(path).st_mode
        if not stat.S_ISDIR(mode):
            os._fail(20, path)
    except OSError:
        if not ignore_errors:
            raise
        return
    _rmtree(path, ignore_errors)


def _rmtree(path, ignore_errors):
    try:
        names = os.listdir(path)
    except FileNotFoundError:
        return
    except OSError:
        if not ignore_errors:
            raise
        names = []
    for name in names:
        full = os.path.join(path, name)
        if os.path.isdir(full) and not os.path.islink(full):
            _rmtree(full, ignore_errors)
        else:
            try:
                os.unlink(full)
            except FileNotFoundError:
                continue
            except OSError:
                if not ignore_errors:
                    raise
    try:
        os.rmdir(path)
    except FileNotFoundError:
        return
    except OSError:
        if not ignore_errors:
            raise


# os.path.basename without the trailing slashes
def _basename(path):
    return os.path.basename(path.rstrip("/"))


def _destinsrc(src, dst):
    s = os.path.abspath(src)
    d = os.path.abspath(dst)
    if not s.endswith("/"):
        s += "/"
    if not d.endswith("/"):
        d += "/"
    return d.startswith(s)


def move(src, dst, copy_function=copy2):
    s = os.fspath(src)
    real_dst = os.fspath(dst)
    if os.path.isdir(real_dst):
        if _samefile(s, real_dst) and not os.path.islink(s):
            # We might be on a case insensitive filesystem,
            # perform the rename anyway.
            os.rename(s, real_dst)
            return None
        real_dst = os.path.join(real_dst, _basename(s))
        if os.path.exists(real_dst):
            raise Error("Destination path '%s' already exists" % real_dst)
    try:
        os.rename(s, real_dst)
    except OSError:
        if os.path.islink(s):
            os.symlink(os.readlink(s), real_dst)
            os.unlink(s)
        elif os.path.isdir(s):
            if _destinsrc(s, os.fspath(dst)):
                raise Error("Cannot move a directory '%s' into itself '%s'." % (s, os.fspath(dst)))
            copytree(s, real_dst, copy_function=copy_function, symlinks=True)
            rmtree(s)
        else:
            copy_function(s, real_dst)
            os.unlink(s)
    return real_dst


def which(cmd, mode=os.F_OK | os.X_OK, path=None):
    dirname, cmd = os.path.split(os.fspath(cmd))
    if dirname:
        dirs = [dirname]
    else:
        if path is None:
            path = os.environ.get("PATH", os.defpath)
        if not path:
            return None
        dirs = path.split(os.pathsep)
    seen = set()
    for d in dirs:
        if d not in seen:
            seen.add(d)
            name = os.path.join(d, cmd)
            if os.path.exists(name) and os.access(name, mode) and not os.path.isdir(name):
                return name
    return None


def _env_size(name):
    try:
        return int(os.environ.get(name, "0"))
    except ValueError:
        return 0


def get_terminal_size(fallback=(80, 24)):
    columns = _env_size("COLUMNS")
    lines = _env_size("LINES")
    if columns <= 0 or lines <= 0:
        c = 0
        n = 0
        try:
            size = os.get_terminal_size(1)
            c = size.columns
            n = size.lines
        except OSError:
            pass
        if columns <= 0:
            columns = c or fallback[0]
        if lines <= 0:
            lines = n or fallback[1]
    return os.terminal_size((columns, lines))
