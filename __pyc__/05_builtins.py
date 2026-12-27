# abs(x) is x.__abs__(), as CPython's: int, float and bool define it, and a
# class may (issues/207). It compared with 0 inline, so abs(-0.0) was -0.0
# and a class's __abs__ was never called.
def abs(x):
  return x.__abs__()

def all(iterable):
  for element in iterable:
    if not element:
      return False
  return True

def any(iterable):
  for element in iterable:
    if element:
      return True
  return False

def bin(x): # return integer as string in binary
  if x < 0:
    prefix = "-0b"
    x = -x
  else:
    prefix= "0b"
  if x == 0:
    return prefix + "0"
  s = ""
  while (x > 0):
    if (x&1 == 0):
      s = "0" + s
    else:
      s = "1" + s
    x = x >> 1
  return prefix + s

def oct(x): # return integer as string in octal, as bin() does in binary
  if x < 0:
    prefix = "-0o"
    x = -x
  else:
    prefix = "0o"
  if x == 0:
    return prefix + "0"
  s = ""
  while x > 0:
    s = chr(ord("0") + x % 8) + s
    x = x >> 3
  return prefix + s

def exit(status = 0):
    # CPython raises SystemExit, which a program may catch (kanoodle's
    # `except SystemExit: pass` ends each search). This was a hard C exit,
    # so kanoodle silently stopped after its first search, with rc 0.
    # __pyc_unhandled_exception__ exits with the code when nothing catches it.
    raise SystemExit(status)

# issues/013: minimal `assert` support -- the frontend (PY_assert_stmt
# in python_ifa_build_if1.cc) lowers `assert cond, msg` to
# `if not cond: __pyc_assert_fail__(msg)`, calling this directly by
# name. issue 011 landed real exception control flow, so this now
# raises a catchable AssertionError(msg) -- forward reference to the
# class (defined later, 08_exception.py) is fine: __pyc__/ is
# concatenated as one module before any function body executes.
def __pyc_assert_fail__(msg):
    raise AssertionError(msg)

class range:
  def __pyc_type_name__(self):
    return "range"
  i = 0
  j = 0
  s = 1
  # __pyc_clone_constants__ on the ctor params does three things via
  # gen_class_pyda + ifa/issues/045: per-constant __new__ contours
  # (the flags propagate to the wrapper formals), per-constant range
  # CSs, AND per-receiver-CS method contours (the class gets
  # clone_methods_per_cs, so __pyc_more__/__next__ split per CS in
  # the PER_CS_RECEIVER precision stage). Together `self.i < self.j`
  # folds per clone: an empty receiver's range(0, 0) loop header
  # folds false and its dead body is never type-checked (issue 040:
  # `k=[]; print(k)` next to a non-empty list used to NOTYPE inside
  # list.__str__'s loop). The flags WITHOUT the method-split stage
  # were measured useless -- see issue 040's trace.
  def __init__(self, aj):
    self.j = __pyc_clone_constants__(aj)
    return self;
  def __init__(self, ai, aj, ak = 1):
    self.i = __pyc_clone_constants__(ai)
    self.j = __pyc_clone_constants__(aj)
    self.s = __pyc_clone_constants__(ak)
    return self
  def __iter__(this):
    # A FRESH iterator, as CPython's range_iterator: a range is
    # re-iterable. range used to be its own iterator (__iter__ returned
    # `this` and __next__ advanced self.i), so a range iterated twice
    # was empty the second time -- itertools.product(range(3),
    # range(3)) walks B once per element of A and yielded 3 pairs, not
    # 9, with no diagnostic (sudoku5).
    return __range_iter__(this.i, this.j, this.s)
  def __len__(self):
    # issue 025 R1 "missing sequence ops": reversed(range(n)) needs
    # len()+__getitem__ on range (reversed() is index-based); range
    # had neither, so reversed(range(...)) aborted at runtime
    # ("getter not resolved" -- linalg's first blocker). CPython's
    # exact range-length formula (ceil((j-i)/s) with the sign split
    # so // stays floor division towards the right answer).
    if self.s > 0:
      if self.j <= self.i:
        return 0
      return (self.j - self.i - 1) // self.s + 1
    else:
      if self.j >= self.i:
        return 0
      return (self.i - self.j - 1) // (-self.s) + 1
  def __getitem__(self, idx):
    if idx < 0:
      idx = idx + self.__len__()
    return self.i + idx * self.s
  def __contains__(self, x):
    # `x in range(...)`. python_ifa_build_if1.cc's emit_in_pyda lowers `in`
    # to a direct __contains__ dispatch on the right operand with NO
    # fallback to the iterable protocol, so without this `x in range(n)`
    # resolves to nothing -- the same gap __pyc_generator__.__contains__
    # (09_generator.py) and __pyc_iterator__.__contains__ (00_runtime.py)
    # were each added to plug by hand. range was missed, and it cannot be
    # served by either of those: the bridge is only added to non-builtin
    # classes, and range is a builtin.
    #
    # ARITHMETIC, not a scan, for two independent reasons:
    #   1. It is what CPython does -- range.__contains__ is O(1) for an
    #      int, which is why `10**9 - 1 in range(10**9)` returns at once.
    #   2. It allocates nothing. (range used to be its own iterator, so
    #      a scan here would also have exhausted it; __range_iter__ has
    #      since fixed that.)
    #
    # The modulo is written over two NON-NEGATIVE operands rather than as
    # `(x - self.i) % self.s`, which for a negative step relies on Python's
    # sign-of-divisor modulo and would not survive lowering to C's.
    d = x - self.i
    if self.s > 0:
      if x < self.i or x >= self.j:
        return False
      return d % self.s == 0
    if x > self.i or x <= self.j:
      return False
    return (0 - d) % (0 - self.s) == 0
  def __str__(self):
    return self.__repr__()
  def __repr__(self):
    x = "range(" + repr(self.i) + ", " + repr(self.j)
    if self.s != 1:
      x += ", " + repr(self.s)
    return x + ")"
  def __pyc_tolist__(self):
    # list(range(...)) -- see the list() intercept in
    # python_ifa_build_if1.cc (issue 025).
    r = []
    it = self.__iter__()
    while it.__pyc_more__():
      r.append(it.__next__())
    return r
  def __pyc_tobytes__(self):
    # bytes(range(...)): CPython builds bytes from any iterable of ints.
    return self.__pyc_tolist__().__pyc_tobytes__()

class __range_iter__:
  # list(it) of an iterator: drain what is left, as CPython's list() does.
  def __pyc_tolist__(self):
    r = []
    while self.__pyc_more__():
      r.append(self.__next__())
    return r
  i = 0
  i0 = 0
  j = 0
  s = 1
  def __init__(self, ai, aj, ak):
    # Same annotation as range's ctor, for the same reason: the fold of
    # `self.i < self.j` per constant (issue 040) happens HERE now, in
    # the iterator, so its fields must carry range's constants through.
    self.i = __pyc_clone_constants__(ai)
    self.i0 = __pyc_clone_constants__(ai)
    self.j = __pyc_clone_constants__(aj)
    self.s = __pyc_clone_constants__(ak)
  def __iter__(self):
    return self
  def __pyc_more__(self):
    # ifa/175, for range: `self.i` cannot carry an empty range's fact --
    # once the body is live, `__next__`'s `self.i += self.s` widens it to
    # int64 for good, and the loop feeds itself. `i0` is never written
    # after __init__, and `!=` clones constants, so `range(0, 0)` folds to
    # False here even when `<` shares a contour with non-constant
    # comparisons. (`==` does not clone constants; `!=` does.)
    if self.i0 != self.j:
      if self.s >= 0:
        return self.i < self.j
      else:
        return self.i > self.j
    return False
  def __next__(self):
    x = self.i
    self.i += self.s
    return x

def len(x):
  return x.__len__()

def chr(x):
    return __pyc_c_call__(str, "_CG_chr", int, x)

def ord(x):
    # Dispatched on the receiver, like bytes(x) -> __pyc_tobytes__: str and
    # bytes share a buffer layout, but _CG_ord is a strict C call declaring
    # str, so ord(bytes) compiled to a runtime "C call argument type
    # mismatch" abort (pygasus's `ord(f.read(1))`).
    return x.__pyc_ord__()

def __hex(x):
  if x < 10:
    return chr(ord('0') + x)
  elif x < 16:
    return chr(ord('a') + x - 10)
  else:
    # // not /: int.__truediv__ is Python-3 true division (float).
    return __hex(x // 16) + __hex(x % 16)

def hex(x):
  # Mirror bin()'s sign handling (lines 18-21).  Without this,
  # hex(-1) reduces in __hex's `x < 10` branch to
  # chr(ord('0') + -1) = '/', producing "0x/".
  if x < 0:
    return "-0x" + __hex(-x)
  return "0x" + __hex(x)

def __byte_hex2(x):
  if x < 16:
    return "0" + __hex(x)
  return __hex(x)

def isinstance(obj, ci):
  return __pyc_primitive__(__pyc_symbol__("isinstance"), obj, ci)

# issues/219: the class of obj, as a class value. A direct call `type(x)` is
# lowered to the primitive at its call site (python_ifa_build_if1.cc), so
# each site keeps its own argument type; this body serves `type` used as a
# value. The three-argument form, which makes a class at run time, is
# refused by arity.
def type(obj):
  return __pyc_primitive__(__pyc_symbol__("typeof"), obj)

# issues/219: `getattr(o, name)`, `getattr(o, name, default)` and
# `hasattr(o, name)` are lowered at their call site
# (python_ifa_build_if1.cc): to the member read `o.name`, and to
# `o.name if hasattr(o, name) else default`. A name that is not a literal
# goes through the to_symbol primitive, which the analysis resolves per
# contour (refusing a name it cannot know). Only a call these forms do not
# cover (keyword arguments) reaches these bodies, which read a member no
# class has, so the analysis refuses it at compile time with this name in
# the message.
def getattr(o, name, default=None):
  return o.__pyc_getattr_needs_a_literal_name__

def hasattr(o, name):
  return o.__pyc_hasattr_needs_a_literal_name__

def issubclass(c1, c2):
  return __pyc_primitive__(__pyc_symbol__("issubclass"), c1, c2)

def id(x):
  # Identity as int64: the address for heap objects, the value bits
  # for unboxed scalars (diverges from CPython's every-value-is-an-
  # object identity; fine for the id(a) == id(b) idiom -- issue 025:
  # timsort, pylife).
  return __pyc_primitive__(__pyc_symbol__("id"), x)

def hash(x):
  # Dispatches to __hash__ (defined on str and int today -- issue
  # 025: sudoku1/sudoku2). Deterministic across runs, unlike
  # CPython's seeded str hashing; programs only rely on
  # self-consistency within one run.
  return x.__hash__()

def iter(x, *sentinel):
  # issue 025: functools.reduce (pisang) and voronoi2 call these.
  # iter(f, sentinel) calls f until it returns the sentinel.
  if sentinel:
    return __callable_iter__(x, sentinel[0])
  return x.__iter__()

class __callable_iter__:
  def __init__(self, f, sentinel):
    self.f = f
    self.sentinel = sentinel
    self.done = False
    self.have = False
  def __iter__(self):
    return self
  def __pyc_more__(self):
    if self.have:
      return True
    if self.done:
      return False
    self.value = self.f()
    if self.value == self.sentinel:
      self.done = True
      return False
    self.have = True
    return True
  def __next__(self):
    if not self.__pyc_more__():
      raise StopIteration()
    self.have = False
    return self.value
  def __pyc_tolist__(self):
    r = []
    while self.__pyc_more__():
      r.append(self.__next__())
    return r

def next(it, *default):
  # pyc iterators' __next__ self-advances (list/base/generator
  # iterators all do). Past exhaustion CPython raises StopIteration; ask
  # __pyc_more__ first, as the for-loop protocol does.
  if not it.__pyc_more__():
    # next(it, default): CPython's optional second argument. `*default`
    # rather than a sentinel default, so each call shape is its own
    # contour and a one-argument call's result is never the sentinel's.
    if default:
      return default[0]
    raise StopIteration(it.__pyc_return_value__())
  return it.__next__()

# ---- issue 025 "has no type" bucket: previously-missing builtins ----
# Pure-Python implementations. Py3 returns lazy iterators from
# zip/map/filter/reversed; these return lists (shedskin-style divergence)
# -- equivalent under iteration and list() unless the loop mutates the
# sequence. enumerate is lazy (below) for exactly that reason.

# Any two to four iterables (a generator has no len()), pulled as CPython
# does: an item of `a`, then one of `b`, stopping at the first exhausted, so
# a shorter `a` leaves `b` untouched. One function per count, since the
# tuples' arities differ; the `is None` tests fold per contour.
def zip(a, b, c=None, d=None, strict=False):
  if c is None:
    return __pyc_zip2__(a, b, strict)
  if d is None:
    return __pyc_zip3__(a, b, c, strict)
  return __pyc_zip4__(a, b, c, d, strict)

def __pyc_zip2__(a, b, strict):
  r = []
  ia = a.__iter__()
  ib = b.__iter__()
  while ia.__pyc_more__():
    xa = ia.__next__()
    if not ib.__pyc_more__():
      if strict:
        raise ValueError("zip() argument 2 is shorter than argument 1")
      return r
    xb = ib.__next__()
    r.append((xa, xb))
  if strict:
    if ib.__pyc_more__():
      raise ValueError("zip() argument 2 is longer than argument 1")
  return r

def __pyc_zip3__(a, b, c, strict):
  r = []
  ia = a.__iter__()
  ib = b.__iter__()
  ic = c.__iter__()
  while ia.__pyc_more__():
    xa = ia.__next__()
    if not ib.__pyc_more__():
      if strict:
        raise ValueError("zip() argument 2 is shorter than argument 1")
      return r
    xb = ib.__next__()
    if not ic.__pyc_more__():
      if strict:
        raise ValueError("zip() argument 3 is shorter than arguments 1-2")
      return r
    xc = ic.__next__()
    r.append((xa, xb, xc))
  if strict:
    if ib.__pyc_more__():
      raise ValueError("zip() argument 2 is longer than argument 1")
    if ic.__pyc_more__():
      raise ValueError("zip() argument 3 is longer than arguments 1-2")
  return r

def __pyc_zip4__(a, b, c, d, strict):
  r = []
  ia = a.__iter__()
  ib = b.__iter__()
  ic = c.__iter__()
  id = d.__iter__()
  while ia.__pyc_more__():
    xa = ia.__next__()
    if not ib.__pyc_more__():
      if strict:
        raise ValueError("zip() argument 2 is shorter than argument 1")
      return r
    xb = ib.__next__()
    if not ic.__pyc_more__():
      if strict:
        raise ValueError("zip() argument 3 is shorter than arguments 1-2")
      return r
    xc = ic.__next__()
    if not id.__pyc_more__():
      if strict:
        raise ValueError("zip() argument 4 is shorter than arguments 1-3")
      return r
    xd = id.__next__()
    r.append((xa, xb, xc, xd))
  if strict:
    if ib.__pyc_more__():
      raise ValueError("zip() argument 2 is longer than argument 1")
    if ic.__pyc_more__():
      raise ValueError("zip() argument 3 is longer than arguments 1-2")
    if id.__pyc_more__():
      raise ValueError("zip() argument 4 is longer than arguments 1-3")
  return r

# enumerate is LAZY, as in CPython: it wraps the sequence's own iterator,
# so a loop body that mutates the sequence sees the mutation. The eager
# list this used to build was not "equivalent under iteration": chull's
# CleanVertices does `for i, v in enumerate(vs): ... del vs[i]`, which in
# CPython skips the element after each deletion, and a snapshot visited
# (and deleted) a different set of vertices. __pyc_clone_constants__ puts
# it on the per-creating-contour track, like __list_iter__, so one
# program's enumerates do not share a CS whose `it` unions every wrapped
# iterator.
class __enumerate_iter__:
  it = None
  i = 0
  def __init__(self, it, start):
    self.it = __pyc_clone_constants__(it)
    self.i = start
  def __iter__(self):
    return self
  def __pyc_more__(self):
    return self.it.__pyc_more__()
  def __next__(self):
    x = self.it.__next__()
    n = self.i
    self.i = n + 1
    return (n, x)
  def __pyc_tolist__(self):
    # list(enumerate(x)), and tuple()/sorted()/... through object's
    # __pyc_seq_source__. Consumes, as CPython's list() does.
    r = []
    while self.__pyc_more__():
      r.append(self.__next__())
    return r

def enumerate(iterable, start=0):
  return __enumerate_iter__(iterable.__iter__(), start)

def sum(seq, start=0):
  # int seed + float elements resolves to float via the numeric
  # unification (AVar::num_coerce); `start` also covers `sum(list_of_lists, [])`.
  #
  # Floats are added as CPython 3.12+ does (Python/bltinmodule.c,
  # builtin_sum_impl): Neumaier's compensated summation, the correction
  # added once at the end if it is nonzero and finite. A plain left-to-right
  # sum differs in the last bit (ant's path lengths: 178.84921988630578 vs
  # ...575, which then changed which path won a comparison). The isinstance
  # tests fold per contour, so an int or list sum has no float arithmetic.
  #
  # As in CPython, the FIRST float is added to the running result plainly
  # (PyNumber_Add), and only from then on does a separate double `f`
  # accumulate with compensation `c`; an int after that is added to `f`
  # uncompensated. Keeping `f` apart from `t` matters for the types too:
  # compensating on `t` itself called abs() on a value that is the int start
  # on the first iteration, which merged int and float in abs's contour.
  #
  # The float path is a separate function handed the rest of the iterator,
  # so its float state exists only in a contour that has seen a float: there
  # the isinstance folds true and here it folds false. In one function, a
  # bool flag does not fold (no constant propagation, issues/050) and leaked
  # the float accumulator into int sums' return type, and a None-initialized
  # accumulator is {None, float}, which has no unboxed representation.
  t = start
  it = iter(seq)
  for x in it:
    if isinstance(x, float):
      return __pyc_sum_floats__(t + x, it)
    t = t + x
  return t

def __pyc_sum_floats__(f, it):
  # sum()'s float path from its first float on: CPython's Neumaier loop.
  c = 0.0
  for x in it:
    if isinstance(x, float):
      s = f + x
      if abs(f) >= abs(x):
        c += (f - s) + x
      else:
        c += (x - s) + f
      f = s
    else:
      f = f + x
  if c != 0.0 and c - c == 0.0:
    f = f + c
  return f

# min/max support both call forms via the default-None + `is None`
# narrowing pattern (each call arity/type gets its own EntrySet
# contour; the dead branch is pruned by nil narrowing).
# min/max: the key-is-None branches keep each call contour
# monomorphic via nil narrowing (same pattern as list.sort in
# 04_sequence.py) -- in a key= contour the keyless comparison branch
# is dead, so elements never need __lt__/__gt__ of their own
# (genetic2's `max(self.population, key=fitness)` was its post-FA
# first blocker: `key` had no formal to bind to, the call didn't
# match, and the untyped result cascaded into a codegen assert).
#
# ifa/issues/092: `c=None` is a THIRD plain positional value, not a
# fourth call form; so are `d` to `h`, and `key` is keyword-only, as
# CPython's (min(4, 3, 2, 1) took 1 as its key and answered 2, issues/207).
# More than eight values are a compile error: `*rest` here made unrelated
# calls with a `key=` fail to match (list.sort). Without `c`, `max(r, g,
# b)` silently misbound its 3rd positional arg into `key` (b had no
# third formal to land in), so `key` held a plain value instead of a
# callable -- `key(b)` then tried to call that value, aborting at
# runtime with "matching function not found" (colorsys's
# rgb_to_hls/rgb_to_hsv, which call max(r, g, b)/min(r, g, b) exactly
# like CPython's own source does). None is never a legal value to
# compare (CPython's own `<`/`>` reject it), so it's a safe "not
# provided" sentinel here exactly like it already is for `b`/`key`.
#
# `c is not None` is checked AFTER `b is None`, not before it -- an
# earlier version checked it first and broke the UNRELATED 1-arg
# iterable contour (`max([False, True, False])`, bool_ordering.py):
# merely adding a 4th formal shifted where FA's splitter put the
# earliest branch, collapsing that call's contour into a wrong shared
# one (`m` came out typed as the whole list, not an element) -- the
# same "adding a param disturbs the splitter" fragility this file's
# own sorted() comment already documents. Leaving the original
# `b is None` check as the untouched first branch, exactly as before
# this fix, keeps every pre-existing contour's entry path byte-
# identical; the new 3-value contour only has to coexist with the
# existing 2-arg/key branches below, not preempt them.
class __pyc_no_default_type__:
  pass
__pyc_no_default__ = __pyc_no_default_type__()

# default=: isinstance folds per contour, so a call without one returns only
# elements, and default=None is told apart from no default.
def min(a, b=None, c=None, d=None, e=None, f=None, g=None, h=None, *, key=None, default=__pyc_no_default__):
  if b is None:
    # One pass over any iterable (a generator has no [0]); CPython's
    # ValueError when it is empty.
    first = True
    if key is None:
      for x in a:
        if first:
          m = x
          first = False
        elif x < m:
          m = x
      if first:
        if not isinstance(default, __pyc_no_default_type__):
          return default
        raise ValueError("min() iterable argument is empty")
      return m
    for x in a:
      kx = key(x)
      if first:
        m = x
        km = kx
        first = False
      elif kx < km:
        m = x
        km = kx
    if first:
      if not isinstance(default, __pyc_no_default_type__):
        return default
      raise ValueError("min() iterable argument is empty")
    return m
  if key is not None:
    # issues/271: `key` is called once for each argument, in order.
    m = a
    km = key(a)
    kx = key(b)
    if kx < km:
      m = b
      km = kx
    if c is not None:
      kx = key(c)
      if kx < km:
        m = c
        km = kx
      if d is not None:
        kx = key(d)
        if kx < km:
          m = d
          km = kx
        if e is not None:
          kx = key(e)
          if kx < km:
            m = e
            km = kx
          if f is not None:
            kx = key(f)
            if kx < km:
              m = f
              km = kx
            if g is not None:
              kx = key(g)
              if kx < km:
                m = g
                km = kx
              if h is not None:
                kx = key(h)
                if kx < km:
                  m = h
                  km = kx
    return m
  if c is not None:
    m = min(min(a, b), c)
    if d is not None:
      m = min(m, d)
      if e is not None:
        m = min(m, e)
        if f is not None:
          m = min(m, f)
          if g is not None:
            m = min(m, g)
            if h is not None:
              m = min(m, h)
    return m
  if b < a:
    return b
  return a

def max(a, b=None, c=None, d=None, e=None, f=None, g=None, h=None, *, key=None, default=__pyc_no_default__):
  if b is None:
    # One pass over any iterable (a generator has no [0]); CPython's
    # ValueError when it is empty.
    first = True
    if key is None:
      for x in a:
        if first:
          m = x
          first = False
        elif x > m:
          m = x
      if first:
        if not isinstance(default, __pyc_no_default_type__):
          return default
        raise ValueError("max() iterable argument is empty")
      return m
    for x in a:
      kx = key(x)
      if first:
        m = x
        km = kx
        first = False
      elif kx > km:
        m = x
        km = kx
    if first:
      if not isinstance(default, __pyc_no_default_type__):
        return default
      raise ValueError("max() iterable argument is empty")
    return m
  if key is not None:
    # issues/271: `key` is called once for each argument, in order.
    m = a
    km = key(a)
    kx = key(b)
    if kx > km:
      m = b
      km = kx
    if c is not None:
      kx = key(c)
      if kx > km:
        m = c
        km = kx
      if d is not None:
        kx = key(d)
        if kx > km:
          m = d
          km = kx
        if e is not None:
          kx = key(e)
          if kx > km:
            m = e
            km = kx
          if f is not None:
            kx = key(f)
            if kx > km:
              m = f
              km = kx
            if g is not None:
              kx = key(g)
              if kx > km:
                m = g
                km = kx
              if h is not None:
                kx = key(h)
                if kx > km:
                  m = h
                  km = kx
    return m
  if c is not None:
    m = max(max(a, b), c)
    if d is not None:
      m = max(m, d)
      if e is not None:
        m = max(m, e)
        if f is not None:
          m = max(m, f)
          if g is not None:
            m = max(m, g)
            if h is not None:
              m = max(m, h)
    return m
  if b > a:
    return b
  return a

# reversed(x): x.__pyc_reversed__(), the class's __reversed__ when it
# defines one (a synthesized bridge, python_ifa_build_syms.cc), dict's
# reversed keys, or the sequence protocol (__pyc_any_type__). Still an
# eager list, a documented representation (issues/README.md).
def reversed(seq):
  return seq.__pyc_reversed__()

def pow(base, exp, mod=None):
  if mod is None:
    return base ** exp
  return __pyc_powmod__(base, exp, mod)

def __pyc_powmod__(base, exp, mod):
  if mod == 0:
    raise ValueError("pow() 3rd argument cannot be 0")
  if exp < 0:
    base = __pyc_modinv__(base, mod)
    exp = -exp
  return __pyc_c_call__(int, "_CG_int_powmod", int, base, int, exp, int, mod)

# The inverse of a modulo m, by the extended Euclidean algorithm.
def __pyc_modinv__(a, m):
  n = abs(m)
  r0 = n
  r1 = a % n
  t0 = 0
  t1 = 1
  while r1 != 0:
    q = r0 // r1
    r2 = r0 - q * r1
    r0 = r1
    r1 = r2
    t2 = t0 - q * t1
    t0 = t1
    t1 = t2
  if r0 != 1:
    raise ValueError("base is not invertible for the given modulus")
  return t0

def divmod(a, b):
  # CPython returns (a // b, a % b) as a tuple, and Python's floor
  # division / modulo already carry the sign conventions divmod must
  # match (divmod(-7, 3) == (-3, 2)), so no sign fixup is needed here.
  # An object says for itself: its __divmod__, or __rdivmod__ on the right.
  if hasattr(a, "__divmod__"):
    return a.__divmod__(b)
  if hasattr(b, "__rdivmod__"):
    return b.__rdivmod__(a)
  return (a // b, a % b)

def round(number, ndigits=None):
  # CPython's round() (issues/211): half to even, so round(2.5) is 2. A float
  # with no ndigits gives an int; with ndigits, a float rounded as CPython's
  # double_round does (the exact binary value, so round(2.675, 2) is 2.67).
  # An int stays an int, rounded half-even to 10**-ndigits when ndigits < 0.
  # Anything else calls its __round__. `ndigits is None` and the isinstance
  # tests fold per contour.
  if isinstance(number, float):
    if ndigits is None:
      if number != number:
        raise ValueError("cannot convert float NaN to integer")
      if number > 1.7976931348623157e308 or number < -1.7976931348623157e308:
        raise OverflowError("cannot convert float infinity to integer")
      return int(__pyc_c_call__(float, "_CG_round_even", float, number))
    return __pyc_c_call__(float, "_CG_round_ndigits", float, number, int, ndigits)
  if isinstance(number, int):
    if ndigits is None:
      return number
    if ndigits >= 0:
      return number
    if ndigits < -18:
      # 10**19 is past int64, and every int64 is under half of it.
      return 0
    m = 10 ** (-ndigits)
    q = number // m
    r = number % m      # not number - q*m, which can pass int64 when the answer does not
    if 2 * r > m or (2 * r == m and q % 2 == 1):
      q += 1
    return q * m
  if ndigits is None:
    return number.__round__()
  return number.__round__(ndigits)

def map(f, seq):
  r = []
  for x in seq:
    r.append(f(x))
  return r

def filter(f, seq):
  # CPython: `filter(None, it)` keeps the items that are true (sokoban's
  # `filter(None, board.splitlines())` drops empty lines). It used to call
  # f(x) regardless, a call on None. `f is None` folds per contour, so a
  # None `f` never reaches the call.
  r = []
  if f is None:
    for x in seq:
      if x:
        r.append(x)
    return r
  for x in seq:
    if f(x):
      r.append(x)
  return r

def sorted(seq, key=None, reverse=False):
  # CPython's signature; list.sort does the work (stable, O(n log^2 n),
  # 04_sequence.py). This used to take `seq` only, because adding defaulted
  # parameters once shifted the FA splitter enough that builtins_batch's
  # sum() lost its per-call-site contours (issue 033/040 split-order
  # fragility). That no longer reproduces: neural1's
  # `sorted(..., reverse=True)` needs the parameters (2026-10-07).
  r = []
  for x in seq:
    r.append(x)
  r.sort(key=key, reverse=reverse)
  return r

def repr(x):
  return x.__repr__()

def format(value, format_spec=""):
  return value.__format__(format_spec)

def ascii(x):
  r = x.__repr__()
  if __pyc_exc__ is not None:
    return ""
  return __pyc_fmt_ascii__(r)

# A repr with its non-ASCII characters escaped: ascii(), %a and !a. A str
# holds UTF-8 bytes (issues/203), decoded here to code points.
def __pyc_fmt_ascii__(r):
  if __pyc_c_call__(int, "_CG_str_is_ascii", str, r):
    return r
  out = []
  n = len(r)
  i = 0
  while i < n:
    o = ord(r[i])
    if o < 128:
      out.append(r[i])
      i += 1
      continue
    if o >= 240:
      k = 3
      cp = o & 7
    elif o >= 224:
      k = 2
      cp = o & 15
    else:
      k = 1
      cp = o & 31
    i += 1
    while k > 0 and i < n:
      cp = cp * 64 + (ord(r[i]) & 63)
      i += 1
      k -= 1
    if cp < 256:
      out.append("\\x" + __pyc_hex_pad__(cp, 2))
    elif cp < 65536:
      out.append("\\u" + __pyc_hex_pad__(cp, 4))
    else:
      out.append("\\U" + __pyc_hex_pad__(cp, 8))
  return "".join(out)

def __pyc_hex_pad__(x, width):
  return __hex(x).rjust(width, "0")
