__pyc_insert_c_header__('pyc_c_runtime.h')

class __pyc_any_type__:
  def __null__(self):
    return False
  # issues/266: what next() puts in the StopIteration it raises. A generator
  # overrides it with the value its body returned.
  def __pyc_return_value__(self):
    return None
  # next(it) (05_builtins.py). Past exhaustion CPython raises StopIteration;
  # the library's iterators are asked first, as the for-loop protocol does.
  def __pyc_next__(self):
    if not self.__pyc_more__():
      raise StopIteration(self.__pyc_return_value__())
    return self.__next__()
  # issues/174: `fmt % x` with a constant fmt of n conversions lowers to
  # x.__pyc_fmtargs__(n), then indexes 0..n-1 (python_ifa_build_if1.cc). A
  # non-tuple right operand is ONE argument; tuple overrides this. Here, not
  # on `object`: int, float and str do not reach `object`'s methods.
  def __pyc_fmtargs__(self, n):
    if n != 1:
      raise TypeError("not enough arguments for format string")
    return (self,)
  # The type's name, for a message. Each builtin type spells its own out:
  # `type(x)` of a builtin has no run-time value (issues/219), so
  # `type(self).__name__` compiles only where one type is known.
  def __pyc_type_name__(self):
    return "function"
  # issues/200: the value a numeric conversion prints, or CPython's TypeError.
  # `c` is the conversion, for the message. int, float and bool override
  # these; `object` tries __index__, __int__ and __float__. The test before
  # each raise is always true here. It keeps the `return` live: a method that
  # only raises has no value, and __pyc_fmtarg__, which is builtin code and so
  # runs on after it, would be dead from there and give a null.
  def __pyc_fmtint__(self, c):  # %d %i %u
    if __pyc_exc__ is None:
      raise TypeError("%" + c + " format: a real number is required, not " + self.__pyc_type_name__())
    return 0
  def __pyc_fmtindex__(self, c):  # %x %X %o, and a `*` width
    if __pyc_exc__ is None:
      if c == "*":
        raise TypeError("* wants int")
      raise TypeError("%" + c + " format: an integer is required, not " + self.__pyc_type_name__())
    return 0
  def __pyc_fmtfloat__(self):  # %e %f %g
    if __pyc_exc__ is None:
      raise TypeError("must be real number, not " + self.__pyc_type_name__())
    return 0.0
  def __pyc_fmtchar__(self):  # %c
    if __pyc_exc__ is None:
      raise TypeError("%c requires int or char")
    return ""
  # issues/168, 201: `fmt % x` with a format that is NOT a compile-time
  # constant (str.__mod__). Each value renders ITSELF, as text, for the
  # conversion it meets, so no value reaches C as an untyped vararg. The
  # format is taken apart by _CG_fmt_text and _CG_fmt_spec (pyc_c_runtime.h).
  # __pyc_fmtall__ is the whole right operand: one value here, each element
  # for a tuple (generated per arity, python_ifa_main.cc).
  # An argument that raised prints nothing, and neither do those after it: the
  # first error is the one reported.
  def __pyc_fmtarg__(self, spec):
    c = spec[len(spec) - 1]
    if __pyc_exc__ is not None or c == "\x02":  # an argument not printed here
      return ""
    if c == "\x01" or c in "xXo":  # \x01: the integer of a `*`
      i = self.__pyc_fmtindex__("*" if c == "\x01" else c)
      if __pyc_exc__ is not None:
        return ""
      if c == "\x01":
        return str(i)
      return __pyc_c_call__(str, "_CG_fmt_int", str, spec, int, i)
    if c in "diu":
      i = self.__pyc_fmtint__(c)
      if __pyc_exc__ is not None:
        return ""
      return __pyc_c_call__(str, "_CG_fmt_int", str, spec, int, i)
    if c in "eEfFgG":
      d = self.__pyc_fmtfloat__()
      if __pyc_exc__ is not None:
        return ""
      return __pyc_c_call__(str, "_CG_fmt_float", str, spec, float, d)
    if c == "s":
      s = self.__str__()
    elif c == "c":
      s = self.__pyc_fmtchar__()
    else:
      s = self.__repr__()
    if __pyc_exc__ is not None:
      return ""
    if c == "a":
      s = __pyc_fmt_ascii__(s)
    return __pyc_c_call__(str, "_CG_fmt_str", str, spec, str, s)
  # Is a format with no conversions satisfied by it? CPython asks whether it
  # is a mapping, which a list also passes.
  def __pyc_fmt_mapping__(self):
    return False
  def __pyc_fmtall__(self, f):
    n = __pyc_c_call__(int, "_CG_fmt_count", str, f)
    if n == 0:
      if not self.__pyc_fmt_mapping__():
        raise TypeError("not all arguments converted during string formatting")
      return __pyc_c_call__(str, "_CG_fmt_text", str, f, int, 0)
    if n > 1:
      raise TypeError("not enough arguments for format string")
    r = __pyc_c_call__(str, "_CG_fmt_text", str, f, int, 0)
    s = self.__pyc_fmtarg__(__pyc_c_call__(str, "_CG_fmt_spec", str, f, int, 0))
    return __pyc_c_call__(str, "_CG_fmt_join", str, r, str, s, str, __pyc_c_call__(str, "_CG_fmt_text", str, f, int, 1))
  def __pyc_fmtmap__(self, f):  # a format with %(key)s
    if __pyc_exc__ is None:
      raise TypeError("format requires a mapping")
    return ""
  # issues/178: `dict(x)` / `d.update(x)` of a value with no keys(): an
  # iterable of (key, value) pairs. dict and every class defining keys()
  # override it with the mapping form (07_dict.py, gen_class_pyda).
  def __pyc_dict_into__(self, d):
    for pair in self:
      d[pair[0]] = pair[1]
    return d
  def __pyc_to_bool__(self):
    # issues/089: __pyc_any_type__ is ifa's own universal top type
    # (sym_any, python_ifa_sym.cc renames it "__pyc_any_type__") --
    # every type in the lattice specializes it, including
    # closures/functions, which never connect to `object`'s
    # Python-specific class hierarchy at all (they're a core ifa
    # concept, not a user-defined class, so the "bare class inherits
    # object" rule in python_ifa_build_syms.cc never applies to them).
    # Without this, `if some_function:` / `bool(some_function)` had no
    # __pyc_to_bool__ candidate to dispatch to at all. object's own
    # __pyc_to_bool__ (bool()+len()-based) is strictly more specific
    # and still wins for anything that reaches it -- this is only the
    # fallback for receivers that don't, matching CPython's actual
    # default (any object, including any callable, is truthy unless
    # it overrides __bool__/__len__, which a bare function never does).
    return True
  def __not__(self):
    if self.__pyc_to_bool__():
      return False
    return True
  def __str__(self):
    return __pyc_primitive__(__pyc_symbol__("__pyc_to_str__"), self)
  def __pyc_tuplify__(self):
    return __pyc_primitive__(__pyc_symbol__("make_tuple"), self)
  def __pyc_seq_source__(self):
    # issues/110: the list make_seq copies from. Every iterable already
    # implements __pyc_tolist__ (str, bytes, tuple, range, set, dict),
    # so tuple(iterable) inherits list()'s whole iterable surface.
    # `class list` overrides this with identity.
    return self.__pyc_tolist__()
  # !a and %a of a literal format.
  def __pyc_ascii__(self):
    return __pyc_fmt_ascii__(self.__repr__())
  # issues/241: a subscript slice arrives twice. i, j and s are ints, with
  # INT_MIN, INT_MAX and 1 for a missing bound, which is what the built-in
  # sequences' C helpers take; a, b and c are the bounds as written, None
  # for a missing one, which is what a class's own __getitem__ sees in its
  # slice, as CPython's.
  def __pyc_getslice__(self, i, j, s, a, b, c):
    return self.__getitem__(slice(a, b, c))
  def __pyc_setslice__(self, i, j, s, a, b, c, v):
    return self.__setitem__(slice(a, b, c), v)
  def __pyc_delslice__(self, i, j, s, a, b, c):
    return self.__delitem__(slice(a, b, c))
  def __repr__(self):
    return self.__str__()
  def __hash__(self):
    # Identity hash, as CPython's object.__hash__ is, and as shedskin's
    # `long pyobj::__hash__() { return (intptr_t)this; }`. __hash__ existed
    # on str/bytes/numeric/list/tuple and NOWHERE ELSE, so `hash(x)` of a
    # class instance -- or of a function -- compiled with a warning and
    # then died with "matching function not found".
    #
    # On __pyc_any_type__ and NOT on `object`, which is where it was first
    # written and is wrong twice over. A closure never reaches `object`'s
    # class hierarchy at all (see __pyc_to_bool__ below for why), so
    # hash(some_function) still failed there; and defining it on BOTH
    # makes hash() a multi-candidate dispatch that aborts on a plain
    # instance. One definition, on the top type, covers everything.
    return __pyc_primitive__(__pyc_symbol__("id"), self)
  def __pyc_copy__(self):
    # ifa/issues/118: shallow `copy.copy`. The copy PRIMITIVE alone is
    # not a correct implementation of it -- cg.cc emits identity for any
    # destination that is not Type_RECORD, and a generic `list` is
    # Type_PRIMITIVE, so `copy(list(setup))` handed back an ALIAS. chess
    # depends on it: legalMoves does `board2 = copy(board)` and then
    # mutates board2, which silently corrupted the caller's board.
    #
    # Dispatched per type exactly as __pyc_deepcopy__ is, so each shape can
    # say what a shallow copy means for it. This one is the value-type
    # fallback: scalars, strings, tuples and closures, where the prim's
    # identity-or-struct-clone is right.
    return __pyc_primitive__(__pyc_symbol__("copy"), self)
  def __pyc_deepcopy__(self):
    # issues/029 fallback: value types (scalars, strings) and shapes
    # with no per-field recursion (tuples, closures) deep-copy as a
    # shallow copy -- the copy prim is identity for scalars and a
    # one-level struct clone otherwise. Record classes get a
    # SYNTHESIZED recursive override (gen_class_pyda), lists a
    # handwritten one (04_sequence.py).
    return __pyc_primitive__(__pyc_symbol__("copy"), self)
  # reversed(x) by the sequence protocol, CPython's fallback when x has no
  # __reversed__ (05_builtins.py).
  def __pyc_reversed__(self):
    r = []
    i = len(self) - 1
    while i >= 0:
      r.append(self[i])
      i = i - 1
    return r
  def __format__(self, spec):
    # issues/006: default __format__ for classes with no override.
    # CPython's object.__format__ raises TypeError for a non-empty
    # spec; pyc has no exception model yet (issue 011), so this
    # falls back to str() for any spec rather than failing at
    # runtime -- permissive, not exactly CPython's behavior.
    return self.__str__()
  # Issue 028 step 4: `is` / `is not` no longer dispatch to
  # these methods.  The frontend (`python_ifa_build_if1.cc`
  # PY_compare) now lowers ALL `is`/`is not` to one of:
  #   - x is None       → prim_isinstance(x, sym_nil_type)
  #   - None is x       → same
  #   - None is None    → True (constant)
  #   - x is y (other)  → prim_is(x, y)         ← real
  #                                                identity
  # `prim_is` lowers to pointer equality at C and v2 LLVM
  # codegen, matching CPython's identity semantics for
  # non-None operands.
  #
  # These method stubs remain in case someone writes
  # `x.__is__(y)` explicitly; they keep the historical
  # always-False / always-True behavior for backward
  # compatibility, but no idiomatic Python should reach
  # them.
  def __is__(self, x):
    return False
  def __nis__(self, x):
    return True


class object:
  def __pyc_type_name__(self):
    return type(self).__name__
  def __null__(self):
    return False
  # issues/200: see __pyc_any_type__. A class with __index__, __int__ or
  # __float__ formats as that number.
  def __pyc_fmtint__(self, c):
    if hasattr(self, "__index__"):
      return self.__index__()
    if hasattr(self, "__int__"):
      return self.__int__()
    if __pyc_exc__ is None:
      raise TypeError("%" + c + " format: a real number is required, not " + self.__pyc_type_name__())
    return 0
  def __pyc_fmtindex__(self, c):
    if hasattr(self, "__index__"):
      return self.__index__()
    if __pyc_exc__ is None:
      raise TypeError("%" + c + " format: an integer is required, not " + self.__pyc_type_name__())
    return 0
  def __pyc_fmtfloat__(self):
    if hasattr(self, "__float__"):
      return self.__float__()
    if hasattr(self, "__index__"):
      return self.__index__() + 0.0
    if __pyc_exc__ is None:
      raise TypeError("must be real number, not " + self.__pyc_type_name__())
    return 0.0
  def __pyc_fmtchar__(self):
    if hasattr(self, "__index__"):
      return chr(self.__index__())
    if __pyc_exc__ is None:
      raise TypeError("%c requires int or char")
    return ""
  # issues/196: CPython's object.__init__, which `Base.__init__(self)`
  # reaches when no class in the MRO defines one (shedskin's
  # ModuleVisitor calls `ast_utils.BaseNodeVisitor.__init__(self)`).
  def __init__(self):
    pass
  # CPython's direction: object.__str__ calls __repr__, so a class that
  # defines only __repr__ prints through it (go's Board). The builtins
  # that define only __str__ carry their own `__repr__ -> __str__`.
  def __str__(self):
    return self.__repr__()
  def __repr__(self):
    return "<object>"
  # issues/125: `x in y` lowers to `y.__contains__(x)`. CPython falls back
  # to the iterable protocol when y defines no __contains__, and this is
  # that fallback, verbatim: iter(y), compare each item, consuming what
  # iter() returns (as CPython does). Any class with its own __contains__
  # overrides it; __pyc_iterator__, __pyc_generator__ and __dict_iter__
  # keep their specialized loops.
  def __contains__(self, item):
    for x in self:
      if x == item:
        return True
    return False
  # issues/176: int(x) and float(x) dispatch on the argument (the frontend's
  # synthesized `__coerce__`), so str and bytes can parse and RAISE. Numbers
  # and bool define their own; any other object takes CPython's protocol.
  def __pyc_int__(self):
    return self.__int__()
  def __pyc_float__(self):
    return self.__float__()
  def __pyc_tobytes__(self):
    # bytes(x) (python_ifa_build_if1.cc) dispatches to __pyc_tobytes__,
    # not CPython's real __bytes__ -- bytes/str/list define their own
    # __pyc_tobytes__ overrides below/elsewhere, but a plain user class
    # defining the real __bytes__ dunder (issues/025 TODO item 5,
    # tonyjpegdecoder's BMPFile) had no way to be reached. This default
    # bridges the two names; a class with neither gets the usual
    # "unresolved call '__bytes__'" compile-time reject, matching every
    # other unimplemented-dunder case in this codebase.
    return self.__bytes__()
  # os.fspath(p), and what open() does with its path: a str is its own
  # path (01_str.py) and anything else is asked for __fspath__ (pathlib's
  # paths), a compile error if it has none, where CPython raises TypeError.
  # A method rather than isinstance(p, str), so a value that is a str in one
  # place and a path object in another (`Path("a", p)`'s *args) dispatches;
  # on `object`, not __pyc_any_type__, which str also reaches, so the two
  # candidates are told apart by the class tag.
  def __pyc_fspath__(self):
    return self.__fspath__()
  # CPython's REFLECTED binary operators: `a + b` calls a.__add__(b) and,
  # when type(a) has no __add__, b.__radd__(a). The frontend lowers `a + b`
  # to an __add__ send on a (python_ifa_build_if1.cc), so this is the
  # fallback for a receiver whose class defines no __add__, as object's
  # __gt__ -> __lt__ is for ordering. A class with its own __add__ overrides
  # it; one with neither leaves __radd__ unresolved, a compile error where
  # CPython raises TypeError. Not modelled: CPython's rule that a right
  # operand whose type is a SUBCLASS of the left's is asked first. In a
  # program that mentions NotImplemented, these and __gt__ / __ge__ below
  # return it instead and the operator itself reflects
  # (inject_notimplemented, python_ifa_main.cc; issues/228).
  #
  # On `object`, not __pyc_any_type__: None reaches the latter, and `None + 5`
  # must stay the run-time TypeError of a None receiver (ifa/165), not become
  # an unresolved `int.__radd__`. str defines the ones it lacks itself
  # (01_str.py), for `"dir" / path`.
  def __add__(self, x):
    return x.__radd__(self)
  def __sub__(self, x):
    return x.__rsub__(self)
  def __mul__(self, x):
    return x.__rmul__(self)
  def __truediv__(self, x):
    return x.__rtruediv__(self)
  def __floordiv__(self, x):
    return x.__rfloordiv__(self)
  def __mod__(self, x):
    return x.__rmod__(self)
  def __pow__(self, x):
    return x.__rpow__(self)
  def __lshift__(self, x):
    return x.__rlshift__(self)
  def __rshift__(self, x):
    return x.__rrshift__(self)
  def __and__(self, x):
    return x.__rand__(self)
  def __or__(self, x):
    return x.__ror__(self)
  def __xor__(self, x):
    return x.__rxor__(self)
  def __bool__(self):
    return True
  def __len__(self):
    return 1
  # issues/117: Python's REFLECTED ordering fallback. `a > b` first
  # tries `a.__gt__(b)`; when that does not exist it falls back to
  # `b.__lt__(a)`. pyc's frontend lowers `>` straight to a `__gt__`
  # call (python_ifa_build_if1.cc, PY_CMP_GT), so a class defining only
  # `__lt__` -- which is all Python asks of you, and what voronoi2's
  # Halfedge does -- dispatched to nothing and aborted at runtime with
  # "matching function not found".
  #
  # Defining the fallback HERE rather than in the dispatcher gets the
  # resolution order right for free: a class with its own __gt__
  # overrides this, and one with only __lt__ inherits the reflection.
  #
  # Deliberately only this direction. Reflecting __lt__ to __gt__ as
  # well would make a class defining NEITHER recurse for ever between
  # the two; leaving it undefined keeps that case reporting an
  # unresolved call exactly as it does today. CPython raises TypeError
  # there, so nothing correct is lost.
  def __gt__(self, x):
    return x.__lt__(self)
  def __ge__(self, x):
    return x.__le__(self)
  def __pyc_to_bool__(self):
    # Default truthiness: __bool__() (True unless overridden) combined
    # with __len__() != 0 (1 unless overridden), so a class overriding
    # either gets Python-ish behavior. The previous form negated the
    # __bool__ operand (`(!__bool__()) && ...`), inverting truthiness
    # for every object-derived class (issue 025).
    if self.__bool__():
      return self.__len__() != 0
    return False
  def __not__(self):
    # `not x` sends __not__ straight at x (PY_bool_not); without this
    # fallback a user object -- or a None|T optional-field union, the
    # common `if not self.field:` idiom -- has no receiver and FA
    # reports "expression has no type" (issue 025).
    if self.__pyc_to_bool__():
      return False
    return True
  def __eq__(self, x):
    # CPython default: plain classes compare by identity unless they
    # override __eq__ (python_ifa_build_syms.cc's derive-compare comment:
    # "Python classes default to identity __eq__"). Without this, `a == b`
    # / `a != b` on two instances of a class with no explicit __eq__ is an
    # unresolved call (bh.py's `self != hg.pskip`, a plain Body vs Body
    # compare with no override).
    return __pyc_primitive__(__pyc_symbol__("is"), self, x)
  def __ne__(self, x):
    # `==`, not self.__eq__(x): the operator handles an __eq__ that returns
    # NotImplemented (issues/228).
    return not (self == x)
  def __pyc_tolist__(self):
    # `list(x)` -- the same missing-fallback shape as issues/125.
    #
    # python_ifa_build_if1.cc's list() intercept dispatches
    # __pyc_tolist__ DIRECTLY on the argument, with no fallback to the
    # iterable protocol. Ten builtin classes define it (list, tuple, str,
    # bytes, dict, set, range, the two dict iterators, __pyc_iterator__),
    # and anything else -- a user class, or a pyc_lib class like
    # collections.defaultdict -- could not be passed to list() at all:
    # `list(b)` produced nothing and the failure surfaced downstream as
    # `unresolved call '__iter__'` on the bottom result
    # (shedskin_examples life's `for pos in list(board):`).
    #
    # Unlike __contains__ (issues/125), CONSUMING is the correct semantics
    # here: CPython's `list(it)` exhausts an iterator, and a re-iterable
    # container starts fresh from __iter__, so one definition is right for
    # both and there is no self-iterator hazard to decide first.
    #
    # A class with no __iter__ now fails INSIDE this method rather than at
    # the list() dispatch. That is the same error either way, and the
    # ten builtins keep their own more-specific override.
    r = []
    for v in self:
      r.append(v)
    return r

# issues/116: the bridge from CPython's iterator protocol to pyc's.
#
# pyc's for-loop is PEEK-THEN-FETCH -- `while it.__pyc_more__(): x =
# it.__next__()` -- while CPython's is fetch-until-StopIteration. Every
# iterator in __pyc__/ defines __pyc_more__, but it is not a Python
# method, so no user class and no ported library will ever define one:
# they write __iter__/__next__ and nothing else. `object` used to carry
# a `__pyc_more__` answering False, so such a class iterated ZERO
# times, silently and with no diagnostic. That default is gone with
# this bridge: the only shape it can still catch is a class whose
# `__iter__` returns something implementing NEITHER protocol, and for
# that an unresolved call is the right answer, not an empty loop.
#
# build_syms_pyda adds this class as a base of any class whose body
# defines `__next__` and not `__pyc_more__`, and installs that class's
# own `__next__` as `__pyc_user_next__`. The pair below then sits in
# front of it: __pyc_more__ fetches one value ahead and remembers
# whether there was one, __next__ hands back what was peeked. Exactly
# the shape __pyc_generator__ already uses for coroutine handles.
#
# Bridged classes pay one try/except per element; every builtin
# iterator keeps the cheap path, because they all define __pyc_more__
# and so are never given this base.
class __pyc_iterator__(object):
  # A value was fetched ahead and not handed out yet.
  __pyc_peek_primed__ = False
  # No initializer for __pyc_peek__ on purpose: an `= 0` here would pin
  # the value channel to int for every bridged class, the exact bug
  # issues/114 fixed in __pyc_generator__. Its type comes from
  # __pyc_user_next__'s return type instead.
  def __pyc_more__(self):
    if self.__pyc_peek_primed__:
      return True
    try:
      self.__pyc_peek__ = self.__pyc_user_next__()
      self.__pyc_peek_primed__ = True
    except StopIteration:
      # Not remembered: CPython asks the class again next time.
      return False
    return True
  def __next__(self):
    if self.__pyc_peek_primed__:
      self.__pyc_peek_primed__ = False
      return self.__pyc_peek__
    # The class's own answer, its StopIteration (and that one's value)
    # included (issues/268).
    return self.__pyc_user_next__()
  def __pyc_next__(self):
    return self.__next__()
  def __contains__(self, item):
    # `x in it`. python_ifa_build_if1.cc lowers `in` to a direct
    # __contains__ dispatch with no fallback to the iterable protocol,
    # so without this a bridged class can't be membership-tested at all
    # -- the same gap __pyc_generator__.__contains__ fills (09_generator
    # .py). Consumes the iterator, which is what CPython's `in` does to
    # an iterator too.
    while self.__pyc_more__():
      if self.__next__() == item:
        return True
    return False
  def __pyc_tolist__(self):
    # list(it) / tuple(it) / anything reaching __pyc_seq_source__
    # (__pyc_any_type__ above). Same consuming semantics.
    r = []
    while self.__pyc_more__():
      r.append(self.__next__())
    return r
# issues/227: copies of the values that are not objects with fields.
class __pyc_class_type__:
  # The receiver is a class. Its copy is itself, as in CPython; without this
  # the class's own prototype answers `__pyc_deepcopy__`, with the method its
  # INSTANCES use.
  def __pyc_copy__(self):
    return self
  def __pyc_deepcopy__(self):
    return self
  # issues/229: `type(x) == int` is identity. Without these a class value
  # reached its prototype's `__eq__`, or none.
  def __eq__(self, x):
    return self is x
  def __ne__(self, x):
    return not (self is x)
class __pyc_function_type__:
  def __pyc_copy__(self):
    return self
  def __pyc_deepcopy__(self):
    return self
class __pyc_closure_type__:
  # A bound method. Its copy is itself (nothing can change it); its deepcopy
  # is the same function bound to a deepcopy of the receiver, CPython's
  # copy._deepcopy_method. The parts are [function, receiver].
  def __pyc_copy__(self):
    return self
  def __pyc_deepcopy__(self):
    return __pyc_primitive__(__pyc_symbol__("make"), __pyc_closure_type__,
                             __pyc_primitive__(__pyc_symbol__("index_object"), self, 0),
                             __pyc_primitive__(__pyc_symbol__("index_object"), self, 1).__pyc_deepcopy__())
class __pyc_None_type__:
  def __pyc_type_name__(self):
    return "NoneType"
  def __pyc_translated__(self):  # a translate() table's value: deleted
    return ""
  def __bool__(self):
    return False
  def __eq__(self, x):
    # ifa/issues/090: `None == x` with None as the RECEIVER had no
    # method at all -- unresolved call '__eq__'. None equals nothing but
    # itself, which is identity, the same answer
    # __pyc_any_type__.__eq__ gives. Safe here unlike a __len__ or
    # __getitem__ stub (see the note further down): the result is a
    # bool, so nothing injects None into a container's element type.
    return __pyc_primitive__(__pyc_symbol__("is"), self, x)
  def __ne__(self, x):
    return not self.__eq__(x)
  def __null__(self):
    return True
  def __str__(self):
    return "None"
  def __pyc_to_bool__(self):
    return False
  def __not__(self):
    return True
  def __pyc_copy__(self):
    # None is immutable; a shallow copy is identity.
    return self
  def __pyc_deepcopy__(self):
    # None is immutable; deepcopy is identity (also keeps the nil
    # member of Optional[T] fields typed through the synthesized
    # per-class __pyc_deepcopy__ recursion, issues/029).
    return self
  # NB deliberately NO __getitem__ or __len__ stubs: every container
  # class-body field defaulting to None (__tuple_iter__.thetuple,
  # __list_iter__.thelist, ...) makes {nil, T} unions at THEIR uses,
  # and a stub turns those sites into live multi-candidate dispatches
  # program-wide -- a __getitem__ stub injected None into element
  # unions (printing tuple element 0 became "None": the {nil,int64}
  # str-dispatch null-tests the SCALAR, and 0 is indistinguishable
  # from NULL), and even the value-safe __len__ stub regressed the
  # whole LLVM suite (its dispatch emitter lacks the C backend's
  # nil/untagged routes). The nil arm of an unresolved send is
  # silently dropped under fruntime_errors, which is the right
  # degradation for these.
  # Issue 004: None.__is__(x) is True iff x is also None.
  # Note: the __pyc_None_type__::__is__ path is rarely hit
  # in practice because the frontend (PY_CMP_IS) rewrites
  # `x is None` and `None is x` directly to prim_isinstance
  # against sym_nil_type — bypassing the method dispatch
  # entirely (issue 024).  This stays as a fallback for the
  # case where neither operand is statically the None
  # constant.
  def __is__(self, x):
    return x.__null__()
  def __nis__(self, x):
    if x.__null__():
      return False
    return True

class bool:
  def __pyc_type_name__(self):
    return "bool"
  # issues/200: see __pyc_any_type__.
  def __pyc_fmtint__(self, c):
    return self.__pyc_int__()
  def __pyc_fmtindex__(self, c):
    return self.__pyc_int__()
  def __pyc_fmtfloat__(self):
    return self.__pyc_int__() + 0.0
  def __pyc_fmtchar__(self):
    return chr(self.__pyc_int__())
  # issues/176: int(True) == 1, float(False) == 0.0.
  def __pyc_int__(self):
    if self:
      return 1
    return 0
  def __pyc_float__(self):
    if self:
      return 1.0
    return 0.0
  # bytes %-formatting reads a bool as the int it is (`b'%d' % True`).
  def __pyc_bytes_fmtarg__(self):
    if self:
      return __pyc_bytes_fmtarg__(0, 1, 0.0, b"")
    return __pyc_bytes_fmtarg__(0, 0, 0.0, b"")
  # issues/127: `&` and `|` must split on whether the operand is a bool.
  #
  # bool is an int SUBTYPE, so CPython's rule differs by operand:
  # `True & False` is a bool, while `True & 3` is `1 & 3` == 1 -- an int, on
  # the operands' integer VALUES. The bool-only form these used to have
  #
  #     def __and__(self, x):
  #       if (self): return x
  #       else:      return self
  #
  # is right for a bool `x` and silently wrong for anything else: it returned
  # `3` for `True & 3` (CPython: 1), `False` for `False & 3` (CPython: 0) and
  # `True` for `True | 4` (CPython: 5) -- a wrong VALUE, with zero warnings
  # and exit 0. Both operators are on live corpus paths (tarsalzp's
  # `(b > 0) & (self.divisor(a, b) > 1200)`, rdb's `basis &= ...`).
  #
  # Same shape as __xor__ below, and for the same two reasons: isinstance
  # folds to a single constant per contour so only one arm survives in each
  # caller, and in the non-bool arm the int literal is the RECEIVER -- so it
  # is `int & x`, never `bool & x`. That keeps a bool operand away from the
  # numeric primitives, which reject one, and avoids int() (`int(True)`
  # yields -1 on the LLVM backend).
  # CPython's fallback for a type with no in-place method: `x op= y` is
  # `x = x op y`. Issue 034 synthesizes it for record classes only, so a
  # builtin value type spells it out (rdb's `basis &= MatchRule(...)`).
  def __iadd__(self, x):
    return self.__add__(x)
  def __isub__(self, x):
    return self.__sub__(x)
  def __imul__(self, x):
    return self.__mul__(x)
  def __ior__(self, x):
    return self.__or__(x)
  def __ixor__(self, x):
    return self.__xor__(x)
  def __iand__(self, x):
    return self.__and__(x)
  # The rest of int's operators, on the bool's integer value 0 or 1, in
  # the same form (issues/214): `True >> 1`, `-True`, `True // 2` had no
  # method at all, and isinstance(True, int) now sends a bool down a
  # program's int branch.
  def __floordiv__(self, x):
    if self:
      return 1 // x
    return 0 // x
  def __truediv__(self, x):
    if self:
      return 1 / x
    return 0 / x
  def __mod__(self, x):
    if self:
      return 1 % x
    return 0 % x
  def __pow__(self, x):
    if self:
      return 1 ** x
    return 0 ** x
  def __lshift__(self, x):
    if self:
      return 1 << x
    return 0 << x
  def __rshift__(self, x):
    if self:
      return 1 >> x
    return 0 >> x
  def __neg__(self):
    if self:
      return -1
    return 0
  def __pos__(self):
    if self:
      return 1
    return 0
  def __invert__(self):
    if self:
      return -2
    return -1
  def bit_count(self):
    if self:
      return 1
    return 0
  def __and__(self, x):
    if isinstance(x, bool):
      if self:
        return x
      return self
    if self:
      return 1 & x
    return 0 & x
  def __or__(self, x):
    if isinstance(x, bool):
      if self:
        return self
      return x
    if self:
      return 1 | x
    return 0 | x
  def __not__(self):
    # __pyc_clone_constants__, exactly as __pyc_to_bool__ above uses it
    # and for the same reason: this method MATERIALIZES a fresh bool
    # through a branch, so without a per-constant contour one shared
    # __not__ contour sees `self` as {True, False} and returns {True,
    # False} -- destroying a constant its caller had already folded.
    #
    # That is what made `if x is not None:` behave differently from the
    # equivalent `if x is None: ... else: ...`. The frontend lowers the
    # former to `__not__(isinstance(x, __pyc_None_type__))`
    # (python_ifa_build_if1.cc), and `isinstance` DOES fold to a single
    # constant per contour -- but the __not__ in between merged the
    # contours and handed back a polymorphic bool, so neither branch
    # could be pruned and the dead one was still type-checked.
    #
    # The visible cost was `min`/`max`, whose `b=None, c=None` guards are
    # all of this form: in the 2-argument contour `c` is exactly None,
    # `if c is not None:` should be statically false, and instead its body
    # type-checked `c < m` against None and reported `unresolved call
    # '__lt__'`. 12 corpus programs and 21 of the corpus's 166 unresolved
    # calls were this one merge (ifa/149). Two lines reproduce it:
    #   print(min(2, 9)); print(min(3, 7, 1))
    if __pyc_clone_constants__(self):
      return False
    else:
      return True
  def __eq__(self, x):
    # bool is an int subtype: `True == 1` and `False == 0.0` are True, and
    # a bool equals no non-number. This returned `x` itself for every
    # operand, so `True == 5` printed 5 and `True == "a"` printed "a".
    # Branch-on-self, as the ordering methods below, for the same reason.
    if isinstance(x, bool):
      if (self):
        return x
      else:
        return not x
    if isinstance(x, int) or isinstance(x, float):
      if (self):
        return x == 1
      return x == 0
    return False
  def __ne__(self, x):
    return not self.__eq__(x)
  # bool is an int subtype in Python, so ordering compares as 0/1
  # (`True > False`, `max([some_bools])`). Without these, any
  # ordering of bool values -- e.g. `max()`/`min()`/`sorted()` over a
  # list of comparison results, or a bare `a > b` on two bools --
  # dispatched to nothing ('unresolved call __gt__'); in a large
  # program that unresolved union also destabilized the splitter and
  # cascaded into unrelated NOTYPE collapses (shedskin chess's
  # `nonpawnAttacks` -> `max([... == ...])` poisoning `range(128)`).
  #
  # Expressed with the same branch-on-self form as __eq__ above, over
  # bool results only -- deliberately NOT via `int(self) < int(x)` or
  # a bare `<` primitive: the numeric comparison primitives reject a
  # bool operand ("illegal primitive argument type ... bool"), and the
  # int() route additionally miscompiles on the LLVM backend (int(True)
  # yields -1 there -- a separate bool sign-extension bug). These four
  # need no numeric primitive at all. (Mixed bool/int ordering like
  # `True < 5` is not the target here and is left to whatever the
  # numeric side supports.)
  # bool is an int subtype in Python for ARITHMETIC too: `True + True` is
  # 2, `(a > b) - (a < b)` is the standard three-way compare, and
  # `True ^ False` is True. Without these, every one of those dispatched to
  # nothing -- `unresolved call '__sub__'` in shedskin_examples timsort's
  # `return (a > b) - (a < b)`, `'__xor__'` in quameon's `not(x^y)` and
  # softrender's `if currentInside ^ previousInside:` (issues/125's
  # sibling; the corpus census is in ifa/149).
  #
  # These CANNOT use the branch-on-self-returning-literals form the
  # comparisons above use, even though it is shorter:
  #
  #     def __add__(self, x):        # WRONG
  #       if self:
  #         if x: return 2
  #         return 1
  #       ...
  #
  # That is right for a bool `x` and SILENTLY WRONG for an int one --
  # `True + 5` would return 2 instead of 6. An unresolved call is a loud
  # failure; a wrong answer that compiles clean is the one outcome this
  # project treats as worse than not compiling at all.
  #
  # So: reduce `self` to the int literal 0 or 1 and let the NUMERIC
  # operator run, which is correct for a bool and an int alike. The
  # literal is the receiver, so this is `int + x`, never `bool + x` --
  # measured to work on both backends, and it sidesteps both hazards the
  # comparison comment above records: no numeric primitive ever receives a
  # bool operand, and `int()` is never called (`int(True)` yields -1 on
  # the LLVM backend, a separate sign-extension bug).
  def __add__(self, x):
    if self:
      return 1 + x
    return 0 + x
  def __sub__(self, x):
    if self:
      return 1 - x
    return 0 - x
  def __mul__(self, x):
    if self:
      return 1 * x
    return 0 * x
  def __xor__(self, x):
    # `^` is the one that needs the type split: CPython's `bool ^ bool` is
    # a BOOL (`True ^ False` is `True`, not `1`) while `bool ^ int` is an
    # int (`True ^ 3` is 2). Returning the int for both would print `1`
    # where CPython prints `False`. isinstance folds to a single constant
    # per contour, so only one arm survives in each caller.
    if isinstance(x, bool):
      if self:
        return not x
      return x
    if self:
      return 1 ^ x
    return 0 ^ x
  # Deliberately NOT added: __truediv__, __floordiv__, __mod__, __pow__,
  # __lshift__, __rshift__ and the reflected/in-place forms. No corpus
  # program and no test needs them, and each would be an untested guess at
  # a shape (`__ixor__` on a bool, say) that may not even be reachable.
  def __lt__(self, x):     # self < x  : only False < True
    if self:
      return False
    else:
      return x
  def __le__(self, x):     # self <= x : false only for True <= False
    if self:
      return x
    else:
      return True
  def __gt__(self, x):     # self > x  : only True > False
    if self:
      return not x
    else:
      return False
  def __ge__(self, x):     # self >= x : false only for False >= True
    if self:
      return True
    else:
      return not x
  # abs(True) is 1, an int, as CPython's.
  def __abs__(self):
    if self:
      return 1
    return 0
  def __str__(self):
    if (self):
      return "True"
    else:
      return "False"
  def __pyc_to_bool__(self):
    return __pyc_clone_constants__(self)
  def __format__(self, spec):
    # issues/006: PEP 3101 format-spec mini-language. Matches CPython:
    # bool is an int subtype, so a numeric spec ("d", "x", width, etc.)
    # formats 0/1 as an int; an empty spec falls back to str().
    if len(spec) == 0:
      return self.__str__()
    v = 0
    if self:
      v = 1
    return __pyc_c_call__(str, "_CG_format_int_spec", int, v, str, spec)

class __base_iter__:
  # list(it) of an iterator: drain what is left, as CPython's list() does.
  def __pyc_tolist__(self):
    r = []
    while self.__pyc_more__():
      r.append(self.__next__())
    return r
  thestr = None
  position = 0
  slen = 0
  def __iter__(self):
    # Iterators are self-iterable (Python protocol) -- lets
    # `for x in it:` consume an already-made iterator (functools
    # .reduce, issue 025).
    return self
  def __init__(self, s):
    self.thestr = s
    self.slen = len(s)
  def __pyc_more__(self):
    return self.position < self.slen
  def __next__(self):
    self.position += 1
    return self.thestr.__getitem__(self.position-1)
