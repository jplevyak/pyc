# Exception base class (ifa/issues/042). pyc has no exception
# *control flow* yet (issue 011: raise/try-except don't transfer
# control), but exception *classes* are ordinary classes: programs
# subclass Exception, construct instances, and format them with
# str() -- and without a real builtin Exception, `class X(Exception)`
# resolved the base to a plain non-type Sym whose null meta_type
# segfaulted build_type_hierarchy (amaze, tictactoe, voronoi2, rdb,
# msp_ss in the shedskin corpus). Explicitly derives from object
# (builtin-module classes are exempt from the implicit object base,
# see build_syms_pyda's PY_classdef case) so user subclasses still
# reach object-level defaults (__pyc_to_bool__, __not__, ...) through
# the chain.
#
# `args` is a plain string, not real Python's tuple: every corpus use
# is `Exception("message")` or a subclass with its own __init__, and
# a string field keeps str(e) trivial without tuple formatting.

class BaseException(object):
  args = ""
  # issues/264: what `args` holds. 0: __init__ below has not run (a class with
  # its own, which __pyc_init_str__ and __pyc_init_repr__ speak for); 1: it got
  # no argument; 2: one; 3: `args` is a key's repr (__pyc_key_error__).
  __pyc_given__ = 0
  def __init__(self, args="\0"):
    if args == "\0":
      self.__pyc_given__ = 1
    else:
      self.args = args
      self.__pyc_given__ = 2
  def __str__(self):
    if self.__pyc_given__ == 0 and self.args == "":
      return self.__pyc_init_str__()
    return self.args
  # `Name(arguments)`, the arguments as repr shows them.
  def __repr__(self):
    return self.__pyc_type_name__() + "(" + self.__pyc_args_repr__() + ")"
  def __pyc_args_repr__(self):
    if self.__pyc_given__ == 0 and self.args == "":
      return self.__pyc_init_repr__()
    if self.__pyc_given__ == 1:
      return ""
    if self.__pyc_given__ == 3:
      return self.args
    return repr(self.args)
  # The arguments the class was called with, for a class whose own __init__
  # does not pass them on: CPython keeps those (inject_exception_args,
  # python_ifa_main.cc, overrides both).
  def __pyc_init_str__(self):
    return ""
  def __pyc_init_repr__(self):
    return ""

# Derives from BaseException, as in CPython. It used to derive from
# object with its own copy of __init__/__str__, so the hierarchy was flat:
# `except BaseException` missed an Exception, and the unhandled-exception
# printer's e.__str__() dispatched at run time between two identical
# bodies (ifa/190).
class Exception(BaseException):
  pass

# The standard exception hierarchy's commonly-referenced classes
# (issue 025's "has no type" bucket: an undefined name types as
# nothing and poisons everything downstream -- bh referenced
# SystemExit, tonyjpegdecoder/chaos ValueError, msp_ss KeyError/
# NotImplementedError, rubik RuntimeError, softrender/timsort
# IndexError, sudoku3 AssertionError, voronoi2 StopIteration, ...).
# Flat where CPython nests (LookupError/ArithmeticError subtleties
# don't matter without except-clause matching, issue 011); IOError
# is aliased to OSError as in Python 3.

class SystemExit(BaseException):
  # `code` as in CPython: exit(n) exits with status n once uncaught
  # (__pyc_unhandled_exception__), silently, and a str code is printed to
  # stderr with status 1.
  code = 0
  def __init__(self, code=0):
    self.code = code
  def __pyc_args_repr__(self):
    return repr(self.code)

class KeyboardInterrupt(BaseException):
  pass

class GeneratorExit(BaseException):
  # What a generator's close() raises at the yield it is paused at.
  pass

# What a `finally` suite is reached with when a `return`, `break` or `continue`
# is leaving the statement (emit_leave, python_ifa_build_if1.cc): one variable
# holds one of these, the exception passing through, or None. Never raised.
class __pyc_leave_return__(BaseException):
  pass
class __pyc_leave_break__(BaseException):
  pass
class __pyc_leave_continue__(BaseException):
  pass
def __pyc_leaving_return__():
  return __pyc_leave_return__()
def __pyc_leaving_break__():
  return __pyc_leave_break__()
def __pyc_leaving_continue__():
  return __pyc_leave_continue__()

class StopIteration(Exception):
  # issues/014: carries a generator's `return value`. issues/171 #7:
  # None by default, as in CPython -- a bare/fall-through generator exit
  # and an exhausted iterator both report None. (It used to be 0, an
  # accommodation that printed 0 where CPython prints None.) A generator
  # with `return <value>` passes its value, typed by the generator's own
  # return-type sample (09_generator.py). Does NOT call
  # Exception.__init__ (args stays the inherited "" default).
  value = None
  def __init__(self, value=None):
    self.value = value
  def __pyc_args_repr__(self):
    v = self.value
    return "" if v is None else repr(v)

class ArithmeticError(Exception):
  pass

class ZeroDivisionError(ArithmeticError):
  pass

class OverflowError(ArithmeticError):
  pass

class AssertionError(Exception):
  pass

class AttributeError(Exception):
  pass

# issues/219: what a read of an unset field does. A checked attribute read
# (period_checked) calls it, in place of the read, when the field has not
# been assigned, with CPython's message naming the receiver's class and the
# attribute.
def __pyc_attribute_error__(msg):
  raise AttributeError(msg)

# issues/262: what an attribute of None does (emit_none_attribute_check).
def __pyc_none_attribute_error__(name):
  raise AttributeError("'NoneType' object has no attribute '" + name + "'")

class LookupError(Exception):
  pass

class IndexError(LookupError):
  pass

# str() of one is the key's repr, as in CPython.
class KeyError(LookupError):
  def __str__(self):
    return self.__pyc_args_repr__()

# A missing key of any type: `args` is a str here, so it holds repr(key).
def __pyc_key_error__(text):
  e = KeyError()
  e.args = text
  e.__pyc_given__ = 3
  return e

class EOFError(Exception):
  pass

class MemoryError(Exception):
  pass

class NameError(Exception):
  pass

class NotImplementedError(Exception):
  pass

# The import system's errors. pyc resolves imports at compile time, so it
# never raises these itself; a program raises and catches them (shedskin's
# module finder raises ModuleNotFoundError, its caller catches ImportError).
class ImportError(Exception):
  pass

class ModuleNotFoundError(ImportError):
  pass

class OSError(Exception):
  # None unless a failed system call raised it (issues/207): open() and
  # pyc_lib/os fill them in with __pyc_os_error__ (07_file.py). The
  # OSError(errno, strerror, filename) constructor is not provided.
  errno = None
  strerror = None
  filename = None
  filename2 = None
  def __pyc_args_repr__(self):
    n = self.errno
    if n is None:
      return BaseException.__pyc_args_repr__(self)
    return repr(n) + ", " + repr(self.strerror)

class RuntimeError(Exception):
  pass

# importlib.util.decode_source raises it for a BOM with a non-UTF-8 coding
# cookie, as tokenize does; ast.parse raises it with the position CPython's
# parser reported. CPython's fields and constructor: SyntaxError(msg) leaves
# the position None, and SyntaxError(msg, (filename, lineno, offset, text))
# or its 6-tuple form with (end_lineno, end_offset) sets it. str() appends
# the file's basename and the line, as CPython's SyntaxError_str does.
class SyntaxError(Exception):
  msg = ""
  filename = None
  lineno = None
  offset = None
  text = None
  end_lineno = None
  end_offset = None
  def __init__(self, msg="", details=None):
    self.args = msg
    self.__pyc_given__ = 2 if msg != "" else 1
    self.msg = msg
    if details is not None:
      self.filename = details[0]
      self.lineno = details[1]
      self.offset = details[2]
      self.text = details[3]
      if len(details) > 4:
        self.end_lineno = details[4]
        self.end_offset = details[5]
  def __str__(self):
    f = self.filename
    n = self.lineno
    if f is not None:
      b = f[f.rfind("/") + 1:]
      if n is not None:
        return self.msg + " (" + b + ", line " + str(n) + ")"
      return self.msg + " (" + b + ")"
    if n is not None:
      return self.msg + " (line " + str(n) + ")"
    return self.msg

class TypeError(Exception):
  pass

class ValueError(Exception):
  pass

# Py3 aliases OSError; subclasses here (class-alias assignment is a
# separate, untested shape in the builtin module, and the difference
# is unobservable without except-clause matching).
# open() raises these (07_file.py, __pyc_open_failed__), chosen by errno
# as CPython chooses them.
class FileNotFoundError(OSError):
  pass

class PermissionError(OSError):
  pass

class IsADirectoryError(OSError):
  pass

class FileExistsError(OSError):
  pass

class NotADirectoryError(OSError):
  pass

class BlockingIOError(OSError):
  pass

class ChildProcessError(OSError):
  pass

class InterruptedError(OSError):
  pass

class ProcessLookupError(OSError):
  pass

class TimeoutError(OSError):
  pass

class ConnectionError(OSError):
  pass

class BrokenPipeError(ConnectionError):
  pass

class ConnectionAbortedError(ConnectionError):
  pass

class ConnectionRefusedError(ConnectionError):
  pass

class ConnectionResetError(ConnectionError):
  pass

class IOError(OSError):
  pass

class EnvironmentError(OSError):
  pass

# issue 011 (option C): the pending-exception slot. `raise` stores
# the exception instance here and jumps (to the enclosing try's
# dispatch block, the function's return label so the caller's
# post-call check picks it up, or the module's unhandled block);
# except-dispatch reads it, matches clauses with isinstance, and
# clears it on entering a handler. Deliberately an ordinary
# IF1-visible builtin-module global rather than a hidden C cell:
# FA sees every raise site's store, so the slot's type is the union
# of the classes the program actually raises (plus None), and
# `except X as e:` binding narrows through the standard isinstance
# machinery with zero new analysis concepts.
__pyc_exc__ = None

# What the constructor of a class with abstract methods left calls
# (gen_class_pyda, issues/207).
def __pyc_abstract_instantiation__(msg):
  raise TypeError(msg)


# object.__new__(c, *extra), c a class value (issues/256). `extra` counts the
# arguments after the class, which object.__new__ refuses.
def __pyc_alloc_of__(c, extra=0):
  return c.__pyc_alloc__(extra)


# Reached when a pending exception escapes module-level code (or a
# module-level `raise` has no enclosing try). Mirrors
# __pyc_assert_fail__'s print+exit shape.
def __pyc_unhandled_exception__():
    global __pyc_exc__
    e = __pyc_exc__
    __pyc_exc__ = None  # else the first call below would leave with it (issues/272)
    if isinstance(e, SystemExit):
        c = e.code
        if isinstance(c, str):
            __pyc_file__(__pyc_c_call__(int, "_CG_fstd", int, 2), "<stderr>", "w", "utf-8", "wb").write(c + "\n")
            __pyc_c_call__(int, "::exit", int, 1)
        else:
            __pyc_c_call__(int, "::exit", int, c)
    if e is not None:
        print("Unhandled exception: " + e.__str__())
    __pyc_c_call__(int, "::exit", int, 1)
