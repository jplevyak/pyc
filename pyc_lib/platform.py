# pyc shim for the standard `platform` module, POSIX only (issues/196).
#
# The uname(2) fields, as CPython's platform reads them on a POSIX system:
# system() is "Linux" or "Darwin", machine() "x86_64" or "arm64". Not here
# (a compile error, not a wrong answer): uname(), processor(), architecture(),
# python_version() and the rest.


def _field(i):
    return __pyc_c_call__(str, "_CG_os_uname_field", int, i)


def system():
    return _field(0)


def node():
    return _field(1)


def release():
    return _field(2)


def version():
    return _field(3)


def machine():
    return _field(4)
