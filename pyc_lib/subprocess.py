# pyc shim for the standard `subprocess` module, POSIX only (issues/196).
#
# The call shapes shedskin uses, with CPython's results and errors:
#
#   run(args, check=..., shell=..., cwd=...)  -> CompletedProcess
#   check_output(args, shell=..., cwd=..., encoding=...)
#
# `args` is a list of str (or os.PathLike), or one str: the program alone,
# or with shell=True the command line for /bin/sh -c. A program that cannot
# be run, or a cwd that cannot be entered, raises the OSError CPython raises
# (FileNotFoundError: [Errno 2] No such file or directory: 'prog'), and
# check=True raises CalledProcessError with CPython's message.
#
# The child inherits the parent's stdin, stderr and environment, and with
# run() its stdout. Not here, and a compile error rather than a wrong
# answer: Popen, call, check_call, getoutput, capture_output, stdin/stdout/
# stderr redirection, input, env, timeout and text.

import os

PIPE = -1
STDOUT = -2
DEVNULL = -3


class SubprocessError(Exception):
    pass


class CalledProcessError(SubprocessError):
    def __init__(self, returncode, cmd, output=None, stderr=None):
        self.returncode = returncode
        self.cmd = cmd
        self.output = output
        self.stdout = output
        self.stderr = stderr

    def __str__(self):
        if self.returncode < 0:
            name = __pyc_c_call__(str, "_CG_signal_name", int, -self.returncode)
            if name == "":
                return ("Command '" + str(self.cmd) + "' died with unknown signal " +
                        str(-self.returncode) + ".")
            return ("Command '" + str(self.cmd) + "' died with <Signals." + name +
                    ": " + str(-self.returncode) + ">.")
        return ("Command '" + str(self.cmd) + "' returned non-zero exit status " +
                str(self.returncode) + ".")


class CompletedProcess:
    def __init__(self, args, returncode, stdout=None, stderr=None):
        self.args = args
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr

    def __repr__(self):
        r = "CompletedProcess(args=" + repr(self.args) + ", returncode=" + str(self.returncode)
        if self.stdout is not None:
            r += ", stdout=" + repr(self.stdout)
        if self.stderr is not None:
            r += ", stderr=" + repr(self.stderr)
        return r + ")"

    def check_returncode(self):
        if self.returncode:
            raise CalledProcessError(self.returncode, self.args, self.stdout, self.stderr)


def _arg(a):
    if isinstance(a, str):
        s = a
    else:
        s = os.fspath(a)
    if "\0" in s:
        raise ValueError("embedded null byte")
    return s


def _argv(args, shell):
    if isinstance(args, str):
        argv = [_arg(args)]
    else:
        argv = [_arg(a) for a in args]
    if shell:
        return ["/bin/sh", "-c"] + argv
    return argv


# Start the child; its pid. The failure CPython reports names the program,
# or the cwd when it is the chdir that failed.
def _spawn(args, shell, cwd, out_fd):
    argv = _argv(args, shell)
    d = ""
    if cwd is not None:
        d = _arg(cwd)
    packed = "".join([a + "\0" for a in argv])
    pid = __pyc_c_call__(int, "_CG_os_spawn", str, packed, str, d, int, out_fd)
    if pid < 0:
        e = __pyc_c_call__(int, "_CG_os_err")
        if __pyc_c_call__(int, "_CG_os_spawn_stage") == 1:
            os._fail(e, d)
        os._fail(e, argv[0])
    return pid


def _wait(pid):
    rc = __pyc_c_call__(int, "_CG_os_wait_returncode", int, pid)
    if rc == -1 and __pyc_c_call__(int, "_CG_os_err") != 0:
        os._fail_fd(__pyc_c_call__(int, "_CG_os_err"))
    return rc


def run(args, *, shell=False, cwd=None, check=False):
    rc = _wait(_spawn(args, shell, cwd, -1))
    if check and rc:
        raise CalledProcessError(rc, args)
    return CompletedProcess(args, rc)


# CPython's text mode: decoded, with "\r\n" and "\r" read as "\n".
def _text(out):
    return out.decode().replace("\r\n", "\n").replace("\r", "\n")


def _read_all(fd):
    out = b""
    while True:
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        out += chunk
    return out


def check_output(args, *, shell=False, cwd=None, encoding=None):
    r, w = os.pipe()
    try:
        pid = _spawn(args, shell, cwd, w)
    except OSError:
        os.close(r)
        os.close(w)
        raise
    os.close(w)
    try:
        out = _read_all(r)
    finally:
        os.close(r)
    rc = _wait(pid)
    if encoding is None:
        if rc:
            raise CalledProcessError(rc, args, out)
        return out
    text = _text(out)
    if rc:
        raise CalledProcessError(rc, args, text)
    return text
