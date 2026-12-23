# pyc shim for the standard `glob` module (issues/207): `glob`, `iglob`,
# `escape` and `has_magic`, CPython's algorithm over os.listdir, so names come
# in the order the directory gives them, as CPython's do.
#
# Not provided: `dir_fd`, and bytes patterns (both compile errors). `iglob`
# finds every path before it yields the first.

import os
import fnmatch


def glob(pathname, *, root_dir=None, recursive=False, include_hidden=False):
    root = "" if root_dir is None else os.fspath(root_dir)
    r = _glob(pathname, root, recursive, False, include_hidden)
    if (not pathname or (recursive and _isrecursive(pathname[:2]))) and r and not r[0]:
        r = r[1:]  # the empty string `**` matches first
    return r


def iglob(pathname, *, root_dir=None, recursive=False, include_hidden=False):
    return iter(glob(pathname, root_dir=root_dir, recursive=recursive, include_hidden=include_hidden))


def _glob(pathname, root_dir, recursive, dironly, include_hidden):
    dirname, basename = os.path.split(pathname)
    r = []
    if not has_magic(pathname):
        if basename:
            if os.path.lexists(_join(root_dir, pathname)):
                r.append(pathname)
        elif os.path.isdir(_join(root_dir, dirname)):
            # Patterns ending with a slash should match only directories
            r.append(pathname)
        return r
    if not dirname:
        return _in_dir(root_dir, basename, recursive, dironly, include_hidden)
    if dirname != pathname and has_magic(dirname):
        dirs = _glob(dirname, root_dir, recursive, True, include_hidden)
    else:
        dirs = [dirname]
    for d in dirs:
        for name in _in_dir(_join(root_dir, d), basename, recursive, dironly, include_hidden):
            r.append(os.path.join(d, name))
    return r


# The names in the literal directory `dirname` that `pattern`, one path
# component, matches: CPython's _glob0, _glob1 and _glob2.
def _in_dir(dirname, pattern, recursive, dironly, include_hidden):
    r = []
    if not has_magic(pattern):
        if pattern:
            if os.path.lexists(_join(dirname, pattern)):
                r.append(pattern)
        elif os.path.isdir(dirname):
            r.append(pattern)
        return r
    if recursive and _isrecursive(pattern):
        if not dirname or os.path.isdir(dirname):
            r.append("")
        _rlistdir(dirname, "", dironly, include_hidden, r)
        return r
    hidden = include_hidden or pattern[0] == "."
    for x in _listdir(dirname, dironly):
        if (hidden or x[0] != ".") and fnmatch.fnmatchcase(x, pattern):
            r.append(x)
    return r


def _listdir(dirname, dironly):
    d = dirname if dirname else os.curdir
    try:
        names = os.listdir(d)
    except OSError:
        return []
    if not dironly:
        return names
    return [n for n in names if os.path.isdir(os.path.join(d, n))]


# Every path below `dirname`, relative to it, each directory before what it
# holds. `prefix` is what has been descended so far.
def _rlistdir(dirname, prefix, dironly, include_hidden, out):
    for x in _listdir(dirname, dironly):
        if include_hidden or x[0] != ".":
            p = _join(prefix, x)
            out.append(p)
            _rlistdir(_join(dirname, x), p, dironly, include_hidden, out)


def _join(dirname, basename):
    # It is common if dirname or basename is empty
    if not dirname or not basename:
        return dirname or basename
    return os.path.join(dirname, basename)


def has_magic(s):
    return "*" in s or "?" in s or "[" in s


def _isrecursive(pattern):
    return pattern == "**"


def escape(pathname):
    r = []
    for c in pathname:
        if c == "*" or c == "?" or c == "[":
            r.append("[" + c + "]")
        else:
            r.append(c)
    return "".join(r)
