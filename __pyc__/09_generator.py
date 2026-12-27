# Generator objects (issues/014). A generator function is compiled as
# a C++20 coroutine (pyc_c_runtime.h's _CG_Generator); the coroutine
# handle is smuggled through a plain int field exactly like
# __pyc_file__ smuggles a FILE* (07_file.py). __iter__ returns self
# (a generator is its own iterator, matching real Python) so
# PY_for_stmt's existing generic __iter__/__pyc_more__/__next__
# lowering works unmodified.
#
# `primed` tracks whether the coroutine has already been advanced to
# a value that hasn't been consumed by __next__/send yet. Both
# __pyc_more__ and __next__ check it before deciding whether to
# advance, so two call patterns both work correctly:
#   - for-loop driving: __pyc_more__ (loop condition) advances and
#     primes, __next__ (loop body) consumes without re-advancing --
#     exactly one advance per element, as before.
#   - bare, repeated __next__()/.send() calls with no __pyc_more__ in
#     between (the "interleaved manual next()" case, issue 014 item
#     3): each call finds `primed` False, so each one does its own
#     advance-then-consume -- no missed or double advances.
# Nothing resumes the coroutine until the first __pyc_more__/__next__/
# send call, matching real Python's laziness (creating a generator
# runs none of its body).
#
# .send(v) delivers v as the value of the generator's currently
# paused `x = yield foo` expression, then resumes and returns the
# newly yielded value -- like __next__, but for a non-None delivery.
# Mixing .send() into an in-progress __pyc_more__/__next__ for-loop
# alternation on the same generator is not addressed (not a pattern
# real Python code combines either); .send()-driven and for-loop-
# driven use are independent, not simultaneous, usage modes.
#
# StopIteration(value) on exhaustion (issues/014, landed 2026-08-04):
# __next__/send raise it -- matching real Python's __next__ contract
# -- once advancing reports no more values. __pyc_more__ (the for-loop
# peek used by PY_for_stmt) stays a plain boolean and never raises:
# for-loops never call __next__ past what __pyc_more__ already
# confirmed, so this doesn't affect them, only bare/repeated manual
# __next__()/.send() calls run past exhaustion. `value` is the body's
# own `return X` -- None for a bare `return` or falling off the end, as
# in CPython (issues/171 #7): the body stores it in `self.retval`
# itself, through a hidden formal the wrapper binds to this object
# (build_generator_wrapper, python_ifa_build_if1.cc).
#
# issues/014 (yield from): `has_next == False` after advancing means
# EITHER the generator body ran to completion OR it raised some OTHER
# exception internally -- both reach the coroutine's co_return/done
# state identically (see cg.cc/cg_emit_llvm.cc's is_generator
# P_prim_reply handling: a raise inside the body sets __pyc_exc__,
# a global, then unwinds to the SAME exit label normal completion
# uses). __pyc_exc__ is an ordinary builtin-module global
# (08_exception.py), directly readable here: checking it distinguishes
# the two cases. When set, this is NOT exhaustion -- return without
# raising StopIteration (masking the real exception would be wrong)
# and let it flow out normally; the CALLER's own post-call check
# (emit_exc_check, python_ifa_build_if1.cc -- inserted automatically
# after any user-code call once pyc_program_has_raise is armed)
# propagates it from there, the same mechanism every other raise
# already relies on. Without this check, __next__/.send() would
# incorrectly raise StopIteration instead, masking the real exception
# -- confirmed via a direct repro (`raise` inside a generator body,
# no yield from involved, caught by an outer try/except of the SAME
# exception class: without this fix the wrong exception type reached
# the handler and propagated unhandled instead).

class __pyc_generator__:
  handle = 0
  primed = False
  has_next = False
  # `nextval` and `yielded` are written by the BODY, just before each yield
  # suspends (gen_yield_store, issues/226), as it writes `retval`. nextval
  # has NO initializer: `nextval = 0` would pin the value channel to int
  # (issues/114).
  #
  # `yielded` is True whenever has_next is. The tests below read it for the
  # ANALYSIS: a body with no live yield (it loops over an always-empty
  # list) never stores it, so it stays the constant False, and the code that
  # would read a value nobody yields is dead. The same job `n != 0` does in
  # __list_iter__ (ifa/175).
  yielded = False
  # What throw(e) raises at the yield the body is paused at: the body reads
  # it when it resumes (gen_suspend, python_ifa_build_if1.cc) and sets it
  # back to None. Nothing else writes it, so for a generator nothing throws
  # into it is the constant None and the body has no test.
  thrown = None
  # close(), or throw() before the first next(): the body never runs again.
  closed = False
  def __init__(self):
    # issues/171 #7: nothing to do yet. The wrapper creates this object
    # BEFORE the coroutine body, which receives it to store into; the
    # handle only exists once the body call returns (__pyc_bind__).
    pass
  def __pyc_bind__(self, handle):
    # The coroutine handle: a plain int, opaque to FA (the wrapper routes it
    # through _CG_generator_handle so it can never be constant folded).
    self.handle = handle
  def __iter__(self):
    return self
  def __pyc_return_value__(self):
    # issues/171 #7: this generator's own return value, written by its
    # body into its own object (no int smuggling, typed per generator).
    # `yield from` reads it here rather than as `StopIteration.value`
    # through the global exception slot, which unions every
    # StopIteration in the program (the library iterators' value-less
    # ones included).
    return self.retval
  def __pyc_advance__(self):
    # issues/172: a resume by next() delivers None to the paused yield
    # (__pyc_resume_none__, python_ifa_main.cc, for why it is not a plain
    # None: the priming next() delivers nothing).
    if self.closed:
      return
    self.sendval = __pyc_primitive__(__pyc_symbol__("__pyc_resume_none__"), self, self.sendval)
    self.has_next = __pyc_c_call__(bool, "_CG_generator_advance", int, self.handle)
  def __pyc_more__(self):
    if not self.primed:
      self.__pyc_advance__()
      self.primed = True
    return self.yielded and self.has_next
  def __next__(self):
    if not self.primed:
      self.__pyc_advance__()
    self.primed = False
    return self.__pyc_take__()
  def __pyc_take__(self):
    # The value the body just yielded, or how it ended: the exception it
    # raised, still pending, or StopIteration.
    if self.yielded and self.has_next:
      return self.nextval
    if __pyc_exc__ is not None:
      raise __pyc_exc__
    raise StopIteration(self.__pyc_return_value__())
  def __contains__(self, item):
    # ifa/issues/090 / issues/025 item 4: `x in gen()`.
    # python_ifa_build_if1.cc lowers `in` unconditionally to a direct
    # __contains__ dispatch on the right operand, with no fallback to
    # the general iterable protocol when the method is absent -- so a
    # generator, which has __iter__/__pyc_more__/__next__ but never a
    # __contains__, could not be tested for membership at all. Even
    # `3 in gen()` over plain ints failed ("illegal call argument
    # type"). Exactly the gap __dict_iter__.__contains__ was added for
    # (07_dict.py).
    #
    # Consumes the generator, which is what CPython's `in` does too.
    while self.__pyc_more__():
      if self.__next__() == item:
        return True
    return False
  def __pyc_tolist__(self):
    # `list(gen())`. The list() intercept dispatches __pyc_tolist__
    # directly on its argument, and this class does not inherit
    # object's fallback (00_runtime.py), so `list(g(3))` was an
    # unresolved member. Consumes, as CPython's list() does.
    r = []
    while self.__pyc_more__():
      r.append(self.__next__())
    return r
  def send(self, value):
    # issues/172: the paused `x = yield` reads `value` from this object's
    # `sendval` (PY_yield_expr, python_ifa_build_if1.cc), so it is typed
    # per generator rather than carried through the coroutine as an int.
    self.primed = False
    if not self.closed:
      self.sendval = value
      self.has_next = __pyc_c_call__(bool, "_CG_generator_advance", int, self.handle)
    return self.__pyc_take__()
  def throw(self, e):
    # has_next: paused at a yield. If it is not, the body has not started or
    # has ended, and e is raised here.
    self.primed = False
    if not self.has_next:
      self.closed = True
      raise e
    self.thrown = e
    self.has_next = __pyc_c_call__(bool, "_CG_generator_advance", int, self.handle)
    return self.__pyc_take__()
  def close(self):
    global __pyc_exc__
    self.primed = False
    if self.has_next:
      self.thrown = GeneratorExit()
      self.has_next = __pyc_c_call__(bool, "_CG_generator_advance", int, self.handle)
      if self.has_next:
        raise RuntimeError("generator ignored GeneratorExit")
      # Taken out of the slot first: a call made while it is pending would
      # leave here with it (issues/272).
      e = __pyc_exc__
      __pyc_exc__ = None
      if e is not None and not isinstance(e, (GeneratorExit, StopIteration)):
        raise e
    self.closed = True
  def __pyc_delegate_throw__(self, e):
    # What is thrown into a generator paused at `yield from self`.
    if isinstance(e, GeneratorExit):
      self.close()
      if __pyc_exc__ is None:
        raise e
    return self.throw(e)
