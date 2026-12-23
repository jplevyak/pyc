# contextlib: contextmanager, closing, suppress, nullcontext, redirect_stdout,
# redirect_stderr, chdir, AbstractContextManager (issues/207).
#
# @contextmanager is lowered where it is written (python_ifa_dataclass.cc,
# lower_contextmanager): the generator keeps its body under a hidden name, and
# the function becomes one that returns _GeneratorContextManager over it, with
# the same parameters and defaults.
#
# Not provided, so a compile error: contextmanager called as a function, a
# context manager used as a decorator (ContextDecorator), ExitStack and the
# async ones. The traceback __exit__ gets is always None.
import os
import sys
from abc import ABC, abstractmethod

class AbstractContextManager(ABC):
  def __enter__(self):
    return self
  @abstractmethod
  def __exit__(self, exc_type, exc_value, traceback):
    return None

class _GeneratorContextManager:
  def __init__(self, gen):
    self.gen = gen
  def __enter__(self):
    try:
      return next(self.gen)
    except StopIteration:
      raise RuntimeError("generator didn't yield")
  def __exit__(self, typ, value, traceback):
    if value is None:
      try:
        next(self.gen)
      except StopIteration:
        return False
      self.gen.close()
      raise RuntimeError("generator didn't stop")
    try:
      self.gen.throw(value)
    except StopIteration as exc:
      # The body's own StopIteration is not a normal end of the generator.
      return exc is not value
    except BaseException as exc:
      if exc is not value:
        raise
      return False
    self.gen.close()
    raise RuntimeError("generator didn't stop after throw()")

# Reached only by a use the lowering does not cover.
def contextmanager(func):
  return func.__pyc_contextmanager_is_supported_as_a_decorator_only__

class closing(AbstractContextManager):
  def __init__(self, thing):
    self.thing = thing
  def __enter__(self):
    return self.thing
  def __exit__(self, exc_type, exc_value, traceback):
    self.thing.close()

# `suppress(A, B)` is lowered to a subclass naming its classes
# (lower_suppress).
class suppress(AbstractContextManager):
  def __init__(self, *exceptions):
    self._exceptions = exceptions
  def __enter__(self):
    pass
  def __exit__(self, exctype, excinst, exctb):
    return exctype is not None and issubclass(exctype, self._exceptions)

class nullcontext(AbstractContextManager):
  def __init__(self, enter_result=None):
    self.enter_result = enter_result
  def __enter__(self):
    return self.enter_result
  def __exit__(self, exc_type, exc_value, traceback):
    pass

# print() writes to sys.stdout in a program that can replace it
# (python_ifa_dataclass.cc, lower_print_target).
class redirect_stdout(AbstractContextManager):
  def __init__(self, new_target):
    self._new_target = new_target
    self._old_targets = []
  def __enter__(self):
    self._old_targets.append(sys.stdout)
    sys.stdout = self._new_target
    return self._new_target
  def __exit__(self, exctype, excinst, exctb):
    sys.stdout = self._old_targets.pop()

class redirect_stderr(AbstractContextManager):
  def __init__(self, new_target):
    self._new_target = new_target
    self._old_targets = []
  def __enter__(self):
    self._old_targets.append(sys.stderr)
    sys.stderr = self._new_target
    return self._new_target
  def __exit__(self, exctype, excinst, exctb):
    sys.stderr = self._old_targets.pop()

class chdir(AbstractContextManager):
  def __init__(self, path):
    self.path = path
    self._old_cwd = []
  def __enter__(self):
    self._old_cwd.append(os.getcwd())
    os.chdir(self.path)
  def __exit__(self, exc_type, exc_value, traceback):
    os.chdir(self._old_cwd.pop())
