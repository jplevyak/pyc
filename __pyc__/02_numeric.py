class int:
  def __pyc_type_name__(self):
    return "int"
  # issues/200: see __pyc_any_type__.
  def __pyc_fmtint__(self, c):
    return self
  def __pyc_fmtindex__(self, c):
    return self
  def __pyc_fmtfloat__(self):
    return self + 0.0
  def __pyc_fmtchar__(self):
    if self < 0 or self > 1114111:
      raise OverflowError("%c arg not in range(0x110000)")
    return chr(self)
  # issues/176: int(x) / float(x) dispatch on x (the synthesized __coerce__).
  # Not the coerce primitive: from Python, `int`/`float` as its target name
  # C's 32-bit int and an undeclared `_CG_float`, not int64/float64.
  def __pyc_int__(self):
    return self
  def __pyc_float__(self):
    return self + 0.0
  # The number of one bits in abs(self), as CPython (othello2's bitboards).
  def bit_count(self):
    return __pyc_c_call__(int, "_CG_int_bit_count", int, self)
  def __pyc_translated__(self):  # a translate() table's value
    return chr(self)
  # Binary digits of abs(self): halving toward zero, so the most negative
  # int64, whose negation overflows, counts right too.
  def bit_length(self):
    n = 0
    x = self
    while x != 0:
      if x < 0:
        x = -(x // 2 + x % 2)
      else:
        x = x >> 1
      n += 1
    return n
  def is_integer(self):
    return True
  def as_integer_ratio(self):
    return (self, 1)
  def conjugate(self):
    return self
  def to_bytes(self, length=1, byteorder="big", signed=False):
    if byteorder != "big" and byteorder != "little":
      raise ValueError("byteorder must be either 'little' or 'big'")
    if length < 0:
      raise ValueError("length argument must be non-negative")
    if self < 0 and not signed:
      raise OverflowError("can't convert negative int to unsigned")
    out = []
    x = self
    i = 0
    while i < length:
      out.append(x & 255)
      x = x >> 8
      i += 1
    # What is left must be only the sign, and with signed the top bit too.
    ok = x == 0
    if signed:
      if self < 0:
        ok = x == -1 and (length == 0 or out[length - 1] >= 128)
      elif ok and length > 0:
        ok = out[length - 1] < 128
    if not ok:
      raise OverflowError("int too big to convert")
    if byteorder == "big":
      out.reverse()
    return out.__pyc_tobytes__()
  # An int is 64 bits here, so a value past that raises rather than wraps
  # (issues/177).
  @staticmethod
  def from_bytes(data, byteorder="big", signed=False):
    if byteorder != "big" and byteorder != "little":
      raise ValueError("byteorder must be either 'little' or 'big'")
    b = data.__pyc_tolist__()
    if byteorder == "little":
      b.reverse()
    x = 0
    if signed and len(b) > 0 and b[0] >= 128:
      x = -1
    for c in b:
      if x > 36028797018963967 or x < -36028797018963968:
        raise OverflowError("pyc: int.from_bytes: value does not fit in 64 bits")
      x = x * 256 + c
    return x
  # bytearray(n): n zero bytes (the frontend's bytearray(x) dispatch).
  def __pyc_tobytearray__(self):
    return bytearray(self)
  # bytes %-formatting's uniform argument record (01b_bytes.py).
  def __pyc_bytes_fmtarg__(self):
    return __pyc_bytes_fmtarg__(0, self, 0.0, b"")
  # A right operand that is a class instance takes the operator through its
  # reflected method, as CPython does when int's returns NotImplemented:
  # `2 * vector`, `3 * timedelta(1)`. `object` is the base of the classes
  # only; a number, str or container is none here, so the test folds away
  # (issues/207).
  def __add__(self, x):
    if isinstance(x, object):
      return x.__radd__(self)
    return __pyc_operator__(self, __pyc_symbol__("+"), x)
  def __sub__(self, x):
    if isinstance(x, object):
      return x.__rsub__(self)
    return __pyc_operator__(self, __pyc_symbol__("-"), x)
  def __mul__(self, x):
    if isinstance(x, object):
      return x.__rmul__(self)
    # n * [x] / n * (x,) / n * "s" / n * b"s": int has no primitive
    # multiply against a sequence, so reflect to the sequence's
    # __rmul__ (issue 025 R1 "missing sequence ops" -- rubik2/
    # tictactoe's `20*[0]`/`edge*[0]`). str/bytes case: sha.py's
    # padding idiom `(blocksize - len(s) % blocksize) * b"\x00"` --
    # without this, the blind __pyc_operator__ fallback below emitted
    # a raw C `*` between an int and a char*.
    if isinstance(x, list):
      return x.__rmul__(self)
    if isinstance(x, str):
      return x.__rmul__(self)
    if isinstance(x, bytes):
      return x.__rmul__(self)
    return __pyc_operator__(self, __pyc_symbol__("*"), x)
  def __truediv__(self, x):
    if isinstance(x, object):
      return x.__rtruediv__(self)
    # Python 3 true division: int / anything yields a float. Coerce
    # BOTH operands so the `/` prim performs float division -- the
    # raw prim on two ints is C integer division (__floordiv__'s
    # job), and the LLVM emitter doesn't insert sitofp for a mixed
    # float/int prim (fdiv double, i64 is invalid IR; same gap noted
    # in pyc_lib/random.py). float() of a float is identity.
    # (issue 025: made mandelbrot's `y/40 - 0.5` produce real
    # coordinates instead of 0/-1.)
    return __pyc_operator__(float(self), __pyc_symbol__("/"), float(x))
  def __mod__(self, x):
    if isinstance(x, object):
      return x.__rmod__(self)
    # A zero divisor raises, as CPython's (issues/175); C's % traps.
    if x == 0:
      if isinstance(x, float):
        raise ZeroDivisionError("float modulo")
      raise ZeroDivisionError("integer modulo by zero")
    return __pyc_operator__(self, __pyc_symbol__("%"), x)
  def __pow__(self, x):
    if isinstance(x, object):
      return x.__rpow__(self)
    return __pyc_operator__(self, __pyc_symbol__("**"), x)
  def __lshift__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("<<"), x)
  def __rshift__(self, x):
    return __pyc_operator__(self, __pyc_symbol__(">>"), x)
  def __or__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("|"), x)
  def __xor__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("^"), x)
  def __and__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("&"), x)
  def __floordiv__(self, x):
    if isinstance(x, object):
      return x.__rfloordiv__(self)
    # Python floors; C `/` truncates toward zero, so a bare prim gave
    # -7 // 3 == -2 instead of -3. _CG_int_floordiv truncates and steps
    # down when the signs differ and the division is inexact. (This was
    # `(self - self % x) / x`, whose subtraction passes int64 near its
    # limits: -9223372036854775807 // 10**18 was 8, not -10 -- issues/211.)
    # It is one runtime call, not Python-level q * x / q - 1: those method
    # calls, with an operand the permissive coercion widens, kept flow
    # analysis from finishing its first pass on fysphun (issues/212). A
    # float right operand floors as a float, as CPython's does.
    if isinstance(x, float):
      if x == 0.0:
        raise ZeroDivisionError("float floor division by zero")
      return float(self).__floordiv__(x)
    # A zero divisor raises, as CPython's (issues/175); C's / traps.
    if x == 0:
      raise ZeroDivisionError("integer division or modulo by zero")
    return __pyc_c_call__(int, "_CG_int_floordiv", int, self, int, x)
  def __iadd__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("+"), x)
  def __isub__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("-"), x)
  def __imul__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("*"), x)
  def __itruediv__(self, x):
    # /= is true division too (see __truediv__).
    return __pyc_operator__(float(self), __pyc_symbol__("/"), float(x))
  def __imod__(self, x):
    return self.__mod__(x)
  def __ipow__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("**"), x)
  def __ilshift__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("<<"), x)
  def __irshift__(self, x):
    return __pyc_operator__(self, __pyc_symbol__(">>"), x)
  def __ior__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("|"), x)
  def __ixor__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("^"), x)
  def __iand__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("&"), x)
  def __ifloordiv__(self, x):
    # `x //= y` floors like `//` (it was a bare C `/`, so -7 //= 3 gave -2).
    return self.__floordiv__(x)
  def __invert__(self):
    return __pyc_operator__(__pyc_symbol__("~"), self)
  def __pos__(self):
    return __pyc_operator__(__pyc_symbol__("+"), self)
  def __neg__(self):
    return __pyc_operator__(__pyc_symbol__("-"), self)
  # abs(x) dispatches here (05_builtins.py), as CPython's does.
  def __abs__(self):
    if self < 0:
      return -self
    return self
  def __not__(self):
    return __pyc_operator__(__pyc_symbol__("!"), self)
  def __eq__(self, x):
    # CPython: a number never equals a non-number (`1 == "a"` is False;
    # int.__eq__ returns NotImplemented, and so does the other side).
    # The raw prim on a str or tuple operand was refused as an illegal
    # primitive argument, which made a heterogeneous tuple's count/index/
    # `in` uncompilable. isinstance folds per contour. A {None, int} x
    # (issues/048) is one contour, and narrowing does not compose through
    # the `or` below (ifa/025), so None is tested first: it narrows.
    if x is None:
      return False
    if isinstance(x, int) or isinstance(x, float) or isinstance(x, bool):
      return __pyc_operator__(self, __pyc_symbol__("=="), x)
    return False
  def __ne__(self, x):
    if x is None:  # see __eq__
      return True
    if isinstance(x, int) or isinstance(x, float) or isinstance(x, bool):
      return __pyc_operator__(__pyc_clone_constants__(self), __pyc_symbol__("!="), __pyc_clone_constants__(x))
    return True
  def __lt__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("<"), x)
  def __le__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("<="), x)
  def __gt__(self, x):
    return __pyc_operator__(self, __pyc_symbol__(">"), x)
  def __ge__(self, x):
    return __pyc_operator__(self, __pyc_symbol__(">="), x)
  def __hash__(self):
    return self
  def __bool__(self):
     return self != 0
  def __null__(self):
     return False
  def __str__(self):
    # D.4: library implementation of int → str via libc snprintf,
    # replacing the C++ emit_prim_to_string path. _CG_str_from_int
    # is a typed runtime helper that allocates a pyc str buffer
    # and formats self into it. Both backends resolve the symbol
    # against the same definition: static-inline copy in
    # pyc_c_runtime.h for the C backend, libpyc_runtime.a for the
    # LLVM backend (Phase D.3.5).
    return __pyc_c_call__(str, "_CG_str_from_int",
                          int, self)
  def __pyc_to_bool__(self):
    return self != 0
  def __format__(self, spec):
    # issues/006: PEP 3101 format-spec mini-language (f-string
    # `{x:spec}` / `format(x, spec)`). _CG_format_int_spec parses
    # `spec` and does the actual formatting/padding in C.
    return __pyc_c_call__(str, "_CG_format_int_spec",
                          int, self, str, spec)

class float:
  def __pyc_type_name__(self):
    return "float"
  # issues/200: see __pyc_any_type__. %d truncates; %x refuses a float.
  def __pyc_fmtint__(self, c):
    return self.__pyc_int__()
  def __pyc_fmtfloat__(self):
    return self
  # issues/176: see int's. Truncates toward zero, as CPython's int(float).
  def __pyc_int__(self):
    return __pyc_c_call__(int, "_CG_float_to_int64", float, self)
  def __pyc_float__(self):
    return self
  def is_integer(self):
    return self - self == 0.0 and self % 1.0 == 0.0
  def conjugate(self):
    return self
  # Exact: doubling moves only the exponent. The pair is in lowest terms,
  # since the doubling stops at the first integer.
  def as_integer_ratio(self):
    if self != self:
      raise ValueError("cannot convert NaN to integer ratio")
    if self - self != 0.0:
      raise OverflowError("cannot convert Infinity to integer ratio")
    x = self
    d = 1
    while x % 1.0 != 0.0:
      if d >= 4611686018427387904:
        raise OverflowError("pyc: float.as_integer_ratio: value does not fit in 64 bits")
      x = x * 2.0
      d = d * 2
    if x >= 9223372036854775808.0 or x < -9223372036854775808.0:
      raise OverflowError("pyc: float.as_integer_ratio: value does not fit in 64 bits")
    return (int(x), d)
  # CPython's float.hex(): every step scales by a power of two, so exact.
  def hex(self):
    if self - self != 0.0:
      return str(self)
    sign = ""
    if str(self)[0] == "-":
      sign = "-"
    m = abs(self)
    if m == 0.0:
      return sign + "0x0.0p+0"
    e = 0
    while m >= 2.0:
      m = m / 2.0
      e += 1
    while m < 1.0 and e > -1022:
      m = m * 2.0
      e -= 1
    lead = int(m)
    m = m - float(lead)
    r = sign + "0x" + str(lead) + "."
    i = 0
    while i < 13:
      m = m * 16.0
      k = int(m)
      m = m - float(k)
      r = r + "0123456789abcdef"[k]
      i += 1
    if e < 0:
      return r + "p" + str(e)
    return r + "p+" + str(e)
  def __pyc_bytes_fmtarg__(self):
    return __pyc_bytes_fmtarg__(1, 0, self, b"")
  def __add__(self, x):
    if isinstance(x, object):
      return x.__radd__(self)
    return __pyc_operator__(self, __pyc_symbol__("+"), x)
  def __sub__(self, x):
    if isinstance(x, object):
      return x.__rsub__(self)
    return __pyc_operator__(self, __pyc_symbol__("-"), x)
  def __mul__(self, x):
    if isinstance(x, object):
      return x.__rmul__(self)
    return __pyc_operator__(self, __pyc_symbol__("*"), x)
  def __truediv__(self, x):
    if isinstance(x, object):
      return x.__rtruediv__(self)
    return __pyc_operator__(self, __pyc_symbol__("/"), x)
  def __mod__(self, x):
    if isinstance(x, object):
      return x.__rmod__(self)
    return __pyc_operator__(self, __pyc_symbol__("%"), x)
  def __pow__(self, x):
    if isinstance(x, object):
      return x.__rpow__(self)
    return __pyc_operator__(self, __pyc_symbol__("**"), x)
  def __floordiv__(self, x):
    if isinstance(x, object):
      return x.__rfloordiv__(self)
    # float // float is floor(a / b) AS A FLOAT (7.0 // 2.0 == 3.0), not
    # the quotient -- a bare prim `/` returned 3.5. CPython's algorithm, in
    # the runtime: `(self - self % x) / x` gave a zero the wrong sign
    # (-1.0 // -2.5 was -0.0; issues/211).
    return __pyc_c_call__(float, "_CG_float_floordiv", float, self, float, float(x))
  def __iadd__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("+"), x)
  def __isub__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("-"), x)
  def __imul__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("*"), x)
  def __itruediv__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("/"), x)
  def __imod__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("%"), x)
  def __ipow__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("**"), x)
  def __ifloordiv__(self, x):
    # `x //= y` floors like `//` (it was a bare `/`: -7.0 //= 2.0 gave -3.5).
    return self.__floordiv__(x)
  # NB deliberately no __invert__: CPython's float has no `~` (bitwise
  # invert is int-only; `~3.14` raises TypeError). float used to define
  # one anyway, so any receiver whose static type merely *included*
  # float alongside int let `~x` dispatch to it instead of surfacing as
  # a type error -- and P_prim_not's float-immediate case was an
  # unimplemented assert stub (ifa/if1/num.cc), so a constant-folded
  # `~<float>` crashed the whole compiler (sha.py's `~B`, issue found
  # digging into that crash).
  def __pos__(self):
    return __pyc_operator__(__pyc_symbol__("+"), self)
  def __neg__(self):
    return __pyc_operator__(__pyc_symbol__("-"), self)
  # libm fabs: abs(-0.0) is 0.0, and the sign of a nan is cleared.
  def __abs__(self):
    return __pyc_c_call__(float, "fabs", float, self)
  def __not__(self):
    # The "!" primitive takes ints only: `not 1.5` did not compile.
    return self == 0.0
  def __eq__(self, x):
    # A number never equals a non-number; see int.__eq__.
    if x is None:
      return False
    if isinstance(x, int) or isinstance(x, float) or isinstance(x, bool):
      return __pyc_operator__(self, __pyc_symbol__("=="), x)
    return False
  def __ne__(self, x):
    if x is None:  # see __eq__
      return True
    if isinstance(x, int) or isinstance(x, float) or isinstance(x, bool):
      return __pyc_operator__(self, __pyc_symbol__("!="), x)
    return True
  def __lt__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("<"), x)
  def __le__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("<="), x)
  def __gt__(self, x):
    return __pyc_operator__(self, __pyc_symbol__(">"), x)
  def __ge__(self, x):
    return __pyc_operator__(self, __pyc_symbol__(">="), x)
  def __bool__(self):
    return self != 0.0
  def __null__(self):
    return False
  def __str__(self):
    # D.5: library implementation of float -> str. _CG_str_from_float
    # is CPython's repr: shortest round-trip digits, ".0" on whole
    # numbers, scientific outside [1e-4, 1e16).
    return __pyc_c_call__(str, "_CG_str_from_float", float, self)
  def __pyc_to_bool__(self):
    return self != 0.0
  def __format__(self, spec):
    # issues/006: PEP 3101 format-spec mini-language, see int.__format__.
    return __pyc_c_call__(str, "_CG_format_float_spec", float, self, str, spec)
