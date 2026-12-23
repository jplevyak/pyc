# fractions.Fraction (issues/207), following CPython 3.12's fractions.py.
#
# A numerator or denominator is an int64 here. Arithmetic whose result does not
# fit raises OverflowError, where CPython goes on with a bigger int: the
# result is never a wrong number. Comparing, float() and hash() are exact for
# every value.
#
# Not provided: Decimal and complex operands; a Fraction exponent that is a
# whole number (CPython's result is then a Fraction, and a float otherwise:
# use an int exponent); the 'e' and 'g' format types. sum() needs a start,
# `sum(xs, Fraction(0))`, since the default 0 is an int.
import math

def _mul(a, b):
  if __pyc_c_call__(bool, "_CG_mul_overflows", int, a, int, b):
    raise OverflowError("pyc: a Fraction's numerator or denominator does not fit in 64 bits")
  return a * b

def _add(a, b):
  if __pyc_c_call__(bool, "_CG_add_overflows", int, a, int, b):
    raise OverflowError("pyc: a Fraction's numerator or denominator does not fit in 64 bits")
  return a + b

def _pow(a, n):
  r = 1
  while n > 0:
    if n & 1:
      r = _mul(r, a)
    n >>= 1
    if n > 0:
      a = _mul(a, a)
  return r

def _pow10(n):
  return _pow(10, n)

# From a pair in lowest terms, d > 0.
def _make(n, d):
  f = Fraction()
  f._numerator = n
  f._denominator = d
  return f

def _digits(s):
  # Digits with single underscores between them, as int() allows; "" if not.
  r = ""
  last = "_"
  for c in s:
    if c == "_":
      if last == "_":
        return ""
    elif "0" <= c <= "9":
      r += c
    else:
      return ""
    last = c
  if last == "_":
    return ""
  return r

def _to_int(digits):
  r = 0
  for c in digits:
    r = _add(_mul(r, 10), ord(c) - 48)
  return r

def _bad(text):
  raise ValueError("Invalid literal for Fraction: " + repr(text))

# '3/4', '3 / 4', '-1.25', '.5', '2e-3', with spaces around it.
def _parse(text):
  s = text.strip()
  neg = False
  if s[:1] == "-" or s[:1] == "+":
    neg = s[0] == "-"
    s = s[1:]
  n = 0
  d = 1
  if "/" in s:
    i = s.find("/")
    a = _digits(s[:i].rstrip())
    b = _digits(s[i + 1:].lstrip())
    if a == "" or b == "":
      _bad(text)
    n = _to_int(a)
    d = _to_int(b)
  else:
    e = 0
    i = s.lower().find("e")
    if i >= 0:
      x = s[i + 1:]
      s = s[:i]
      eneg = x[:1] == "-"
      if eneg or x[:1] == "+":
        x = x[1:]
      x = _digits(x)
      if x == "":
        _bad(text)
      e = _to_int(x)
      if eneg:
        e = -e
    frac = ""
    i = s.find(".")
    whole = s
    if i >= 0:
      whole = s[:i]
      if s[i + 1:] != "":
        frac = _digits(s[i + 1:])
        if frac == "":
          _bad(text)
      if whole == "" and frac == "":
        _bad(text)
    if whole != "" or i < 0:
      whole = _digits(whole)
      if whole == "":
        _bad(text)
    # Trailing zeros say nothing, and would overflow for nothing.
    frac = frac.rstrip("0")
    n = _to_int(whole + frac)
    e -= len(frac)
    if n != 0:
      while e < 0 and n % 10 == 0:
        n //= 10
        e += 1
      if e >= 0:
        n = _mul(n, _pow10(e))
      else:
        d = _pow10(-e)
  if neg:
    n = -n
  return (n, d)

# n/d to `prec` decimals, half to even: the digits before and after the point.
def _round_digits(n, d, prec):
  q = n // d
  r = n % d
  frac = []
  for i in range(prec):
    r = _mul(r, 10)
    frac.append(r // d)
    r %= d
  last = q
  if prec > 0:
    last = frac[prec - 1]
  # 2r against d, without doubling r
  up = r > d - r or (r == d - r and last % 2 == 1)
  i = prec - 1
  while up and i >= 0:
    if frac[i] == 9:
      frac[i] = 0
      i -= 1
    else:
      frac[i] += 1
      up = False
  if up:
    q = _add(q, 1)
  return (str(q), "".join([str(x) for x in frac]))

class Fraction:
  def __init__(self, numerator=0, denominator=None):
    n = 0
    d = 1
    if denominator is None:
      if isinstance(numerator, int):
        n = int(numerator)
      elif isinstance(numerator, Fraction):
        n = numerator._numerator
        d = numerator._denominator
      elif isinstance(numerator, float):
        n, d = numerator.as_integer_ratio()
      elif isinstance(numerator, str):
        n, d = _parse(numerator)
      else:
        raise TypeError("argument should be a string or a Rational instance")
    else:
      if isinstance(numerator, Fraction):
        n = numerator._numerator
        d = numerator._denominator
      elif isinstance(numerator, int):
        n = int(numerator)
      else:
        raise TypeError("both arguments should be Rational instances")
      if isinstance(denominator, Fraction):
        n = _mul(n, denominator._denominator)
        d = _mul(d, denominator._numerator)
      elif isinstance(denominator, int):
        d = _mul(d, int(denominator))
      else:
        raise TypeError("both arguments should be Rational instances")
    if d == 0:
      raise ZeroDivisionError("Fraction(%s, 0)" % n)
    if d != 1:
      g = math.gcd(n, d)
      n //= g
      d //= g
      if d < 0:
        n = _mul(n, -1)
        d = _mul(d, -1)
    self._numerator = n
    self._denominator = d

  @classmethod
  def from_float(cls, f):
    return Fraction(f)

  @property
  def numerator(self):
    return self._numerator

  @property
  def denominator(self):
    return self._denominator

  def is_integer(self):
    return self._denominator == 1

  def as_integer_ratio(self):
    return (self._numerator, self._denominator)

  def conjugate(self):
    return +self

  def limit_denominator(self, max_denominator=1000000):
    if max_denominator < 1:
      raise ValueError("max_denominator should be at least 1")
    if self._denominator <= max_denominator:
      return _make(self._numerator, self._denominator)
    p0, q0, p1, q1 = 0, 1, 1, 0
    n, d = self._numerator, self._denominator
    while True:
      a = n // d
      # Too big for int64 is too big for the limit.
      if __pyc_c_call__(bool, "_CG_mul_overflows", int, a, int, q1):
        break
      q2 = _add(q0, a * q1)
      if q2 > max_denominator:
        break
      p0, q0, p1, q1 = p1, q1, _add(p0, _mul(a, p1)), q2
      n, d = d, n - a * d
    k = (max_denominator - q0) // q1
    q = q0 + k * q1
    # 2*d*q <= self._denominator, without the product
    if d <= self._denominator // (2 * q):
      return _make(p1, q1)
    return _make(_add(p0, _mul(k, p1)), q)

  def __repr__(self):
    return "%s(%s, %s)" % (self.__class__.__name__, self._numerator, self._denominator)

  def __str__(self):
    if self._denominator == 1:
      return str(self._numerator)
    return "%s/%s" % (self._numerator, self._denominator)

  # [[fill]align][sign][0][width][,_][.precision](f|F|%)
  def __format__(self, spec):
    if spec == "":
      return str(self)
    if spec[-1] not in "fF%":
      raise ValueError("Invalid format specifier " + repr(spec) +
                       " for object of type 'Fraction' (pyc: only the types 'f', 'F' and '%' are supported)")
    percent = spec[-1] == "%"
    rest = spec[:-1]
    prec = 6
    i = rest.rfind(".")
    if i >= 0:
      p = rest[i + 1:]
      if not p.isdigit():
        raise ValueError("Invalid format specifier " + repr(spec) + " for object of type 'Fraction'")
      prec = int(p)
      rest = rest[:i]
    n = self._numerator
    neg = n < 0
    if neg:
      n = _mul(n, -1)
    if percent:
      n = _mul(n, 100)
    whole, frac = _round_digits(n, self._denominator, prec)
    fill = " "
    align = ">"
    if len(rest) > 1 and rest[1] in "<>=^":
      fill = rest[0]
      align = rest[1]
      rest = rest[2:]
    elif rest[:1] != "" and rest[0] in "<>=^":
      align = rest[0]
      rest = rest[1:]
    sign = ""
    if rest[:1] != "" and rest[0] in "+- ":
      if rest[0] != "-":
        sign = rest[0]
      rest = rest[1:]
    if neg:
      sign = "-"
    zero = len(rest) > 1 and rest[0] == "0" and rest[1].isdigit()
    sep = ""
    if rest[-1:] == "," or rest[-1:] == "_":
      sep = rest[-1]
      rest = rest[:-1]
    if rest != "" and not rest.isdigit():
      raise ValueError("Invalid format specifier " + repr(spec) + " for object of type 'Fraction'")
    width = 0
    if rest != "":
      width = int(rest)
    tail = ""
    if prec > 0:
      tail = "." + frac
    if percent:
      tail += "%"
    if zero:
      least = width - len(sign) - len(tail)
      if sep != "":
        least = 3 * least // 4 + 1
      whole = whole.zfill(least)
    if sep != "":
      first = 1 + (len(whole) - 1) % 3
      grouped = whole[:first]
      for j in range(first, len(whole), 3):
        grouped += sep + whole[j:j + 3]
      whole = grouped
    body = whole + tail
    pad = width - len(sign) - len(body)
    if pad <= 0:
      return sign + body
    if align == ">":
      return fill * pad + sign + body
    if align == "<":
      return sign + body + fill * pad
    if align == "^":
      return fill * (pad // 2) + sign + body + fill * (pad - pad // 2)
    return sign + fill * pad + body

  def _plus(self, nb, db):
    na = self._numerator
    da = self._denominator
    g = math.gcd(da, db)
    if g == 1:
      return _make(_add(_mul(na, db), _mul(da, nb)), _mul(da, db))
    s = da // g
    t = _add(_mul(na, db // g), _mul(nb, s))
    g2 = math.gcd(t, g)
    return _make(t // g2, _mul(s, db // g2))

  def _times(self, nb, db):
    na = self._numerator
    da = self._denominator
    g1 = math.gcd(na, db)
    g2 = math.gcd(nb, da)
    return _make(_mul(na // g1, nb // g2), _mul(da // g2, db // g1))

  def _over(self, nb, db):
    if nb == 0:
      raise ZeroDivisionError("Fraction(%s, 0)" % db)
    if nb < 0:
      return self._times(-db, _mul(nb, -1))
    return self._times(db, nb)

  def _floordiv(self, nb, db):
    return _mul(self._numerator, db) // _mul(self._denominator, nb)

  def _mod(self, nb, db):
    da = self._denominator
    return Fraction(_mul(self._numerator, db) % _mul(nb, da), _mul(da, db))

  def __add__(self, other):
    if isinstance(other, Fraction):
      return self._plus(other._numerator, other._denominator)
    if isinstance(other, int):
      return self._plus(int(other), 1)
    if isinstance(other, float):
      return float(self) + other
    return NotImplemented

  def __radd__(self, other):
    if isinstance(other, int):
      return self._plus(int(other), 1)
    if isinstance(other, float):
      return other + float(self)
    return NotImplemented

  def __sub__(self, other):
    if isinstance(other, Fraction):
      return self._plus(_mul(other._numerator, -1), other._denominator)
    if isinstance(other, int):
      return self._plus(_mul(int(other), -1), 1)
    if isinstance(other, float):
      return float(self) - other
    return NotImplemented

  def __rsub__(self, other):
    if isinstance(other, int):
      return (-self)._plus(int(other), 1)
    if isinstance(other, float):
      return other - float(self)
    return NotImplemented

  def __mul__(self, other):
    if isinstance(other, Fraction):
      return self._times(other._numerator, other._denominator)
    if isinstance(other, int):
      return self._times(int(other), 1)
    if isinstance(other, float):
      return float(self) * other
    return NotImplemented

  def __rmul__(self, other):
    if isinstance(other, int):
      return self._times(int(other), 1)
    if isinstance(other, float):
      return other * float(self)
    return NotImplemented

  def __truediv__(self, other):
    if isinstance(other, Fraction):
      return self._over(other._numerator, other._denominator)
    if isinstance(other, int):
      return self._over(int(other), 1)
    if isinstance(other, float):
      return float(self) / other
    return NotImplemented

  def __rtruediv__(self, other):
    if isinstance(other, int):
      return _make(int(other), 1)._over(self._numerator, self._denominator)
    if isinstance(other, float):
      return other / float(self)
    return NotImplemented

  def __floordiv__(self, other):
    if isinstance(other, Fraction):
      return self._floordiv(other._numerator, other._denominator)
    if isinstance(other, int):
      return self._floordiv(int(other), 1)
    if isinstance(other, float):
      return float(self) // other
    return NotImplemented

  def __rfloordiv__(self, other):
    if isinstance(other, int):
      return _make(int(other), 1)._floordiv(self._numerator, self._denominator)
    if isinstance(other, float):
      return other // float(self)
    return NotImplemented

  def __mod__(self, other):
    if isinstance(other, Fraction):
      return self._mod(other._numerator, other._denominator)
    if isinstance(other, int):
      return self._mod(int(other), 1)
    if isinstance(other, float):
      return float(self) % other
    return NotImplemented

  def __rmod__(self, other):
    if isinstance(other, int):
      return _make(int(other), 1)._mod(self._numerator, self._denominator)
    if isinstance(other, float):
      return other % float(self)
    return NotImplemented

  def __divmod__(self, other):
    return (self // other, self % other)

  def __rdivmod__(self, other):
    return (other // self, other % self)

  def __pow__(self, b):
    if isinstance(b, int):
      n = self._numerator
      d = self._denominator
      p = int(b)
      if p >= 0:
        return _make(_pow(n, p), _pow(d, p))
      if n == 0:
        raise ZeroDivisionError("Fraction(%s, 0)" % _pow(d, -p))
      if n < 0:
        return _make(_pow(-d, -p), _pow(_mul(n, -1), -p))
      return _make(_pow(d, -p), _pow(n, -p))
    if isinstance(b, float):
      return _float_pow(float(self), b)
    if isinstance(b, Fraction):
      if b._denominator == 1:
        raise TypeError("pyc: a Fraction exponent that is a whole number is not supported; use an int")
      return _float_pow(float(self), float(b))
    return NotImplemented

  def __rpow__(self, a):
    if isinstance(a, (int, float)):
      if self._denominator == 1:
        raise TypeError("pyc: a Fraction exponent that is a whole number is not supported; use an int")
      return _float_pow(float(a), float(self))
    return NotImplemented

  def __pos__(self):
    return _make(self._numerator, self._denominator)

  def __neg__(self):
    return _make(_mul(self._numerator, -1), self._denominator)

  def __abs__(self):
    if self._numerator < 0:
      return -self
    return +self

  def __int__(self):
    if self._numerator < 0:
      return self.__ceil__()
    return self._numerator // self._denominator

  def __trunc__(self):
    return int(self)

  def __floor__(self):
    return self._numerator // self._denominator

  def __ceil__(self):
    q = self._numerator // self._denominator
    if self._numerator % self._denominator != 0:
      q += 1
    return q

  def __round__(self, ndigits=None):
    if ndigits is None:
      d = self._denominator
      q = self._numerator // d
      r = self._numerator % d
      if r > d - r or (r == d - r and q % 2 != 0):
        q += 1
      return q
    shift = _pow10(abs(ndigits))
    if ndigits > 0:
      return Fraction(round(self * shift), shift)
    return Fraction(_mul(round(self / shift), shift))

  def __float__(self):
    return __pyc_c_call__(float, "_CG_frac_to_double", int, self._numerator, int, self._denominator)

  # Equal to the hash of the int or float it is equal to.
  def __hash__(self):
    if self._denominator == 1:
      return hash(self._numerator)
    return hash(float(self))

  def __bool__(self):
    return self._numerator != 0

  # -1, 0 or 1; 2 when other is a NaN.
  def _cmp(self, other):
    if isinstance(other, Fraction):
      return __pyc_c_call__(int, "_CG_frac_cmp", int, self._numerator, int, self._denominator,
                            int, other._numerator, int, other._denominator)
    if isinstance(other, int):
      return __pyc_c_call__(int, "_CG_frac_cmp", int, self._numerator, int, self._denominator,
                            int, int(other), int, 1)
    return __pyc_c_call__(int, "_CG_frac_cmp_double", int, self._numerator, int, self._denominator,
                          float, other)

  def __eq__(self, other):
    if isinstance(other, (Fraction, int, float)):
      return self._cmp(other) == 0
    return NotImplemented

  def __lt__(self, other):
    if isinstance(other, (Fraction, int, float)):
      return self._cmp(other) == -1
    return NotImplemented

  def __le__(self, other):
    if isinstance(other, (Fraction, int, float)):
      return self._cmp(other) <= 0
    return NotImplemented

  def __gt__(self, other):
    if isinstance(other, (Fraction, int, float)):
      return self._cmp(other) == 1
    return NotImplemented

  def __ge__(self, other):
    if isinstance(other, (Fraction, int, float)):
      c = self._cmp(other)
      return c == 0 or c == 1
    return NotImplemented

def _float_pow(a, b):
  if a < 0.0 and not b.is_integer():
    raise ValueError("pyc: a negative number to a fractional power is complex, which is not supported")
  if a == 0.0 and b < 0.0:
    raise ZeroDivisionError("zero to a negative power")
  return a ** b
