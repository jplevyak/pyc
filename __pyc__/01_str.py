class str:
  def __pyc_type_name__(self):
    return "str"
  # issues/269: `str` called through a value (`map(str, xs)`, `key=str`). The
  # call by name does not come here (build_builtin_call_pyda).
  @__pyc_metamethod__
  def __call__(cls, x):
    return str(x)
  # os.fspath(s) and open(s): a str is its own path (00_runtime.py).
  def __pyc_fspath__(self):
    return self
  def __pyc_translated__(self):  # a translate() table's value
    return self
  def __add__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("::"), x)
  def __iadd__(self, x):
    return __pyc_operator__(self, __pyc_symbol__("::"), x)
  def __str__(self):
    return self
  def __repr__(self):
    # CPython's quoting and escaping (_CG_str_repr); was "'" + self + "'".
    return __pyc_c_call__(str, "_CG_str_repr", str, self)
  def __getitem__(self, key):
    # issues/179: out of range raises; it read the NUL or past it.
    n = __pyc_primitive__(__pyc_symbol__("len"), self)
    if key >= n or key < -n:
      raise IndexError("string index out of range")
    return __pyc_primitive__(__pyc_symbol__("index_object"), self, key)
  def __pyc_getslice__(self, i, j, s, a, b, c):
    # issues/241: a bound may be a variable holding None (`xs[None:n]`).
    if i is None: i = -2147483648
    if j is None: j = 2147483647
    if s is None: s = 1
    # issue 025: str had no __pyc_getslice__ of its own (unlike
    # list/range/bytearray) -- `text[i:j]` fell through to
    # __pyc_any_type__'s generic self.__getitem__(slice(i,j,s))
    # fallback, but __getitem__ above unconditionally treats its key
    # as a single int index (index_object), so it received a slice
    # *object* where an int was expected. Miscompiled to invalid C
    # (_CG_char_from_string given a struct pointer instead of an
    # int) with a clean compile otherwise -- even the simplest
    # `"hello"[1:3]` hit this; string slicing had no test coverage
    # before this fix. Mirrors list.__pyc_getslice__'s shape.
    return __pyc_c_call__(str, "_CG_string_getslice", str, self, int, i, int, j, int, s)
  def __len__(self):
    return __pyc_primitive__(__pyc_symbol__("len"), self)
  def __pyc_to_bool__(self):
    return self.__len__() != 0
  def __iter__(self):
    return __base_iter__(self)
  def __pyc_tolist__(self):
    # list("abc") -> ["a", "b", "c"] -- see the list() intercept in
    # python_ifa_build_if1.cc (issue 025; block.py's first blocker).
    r = []
    for c in self:
      r.append(c)
    return r
  # int(s, base) (python_ifa_build_if1.cc lowers it to this), and int(s).
  # issues/176: the WHOLE string must be a literal, or ValueError, as
  # CPython; strtoll used to read a prefix and return 0 for none.
  def __pyc_int_base__(self, base):
    if not __pyc_c_call__(int, "_CG_str_int_ok", str, self, int, base):
      raise ValueError("invalid literal for int() with base " + str(base) + ": " + self.__repr__())
    return __pyc_c_call__(int, "_CG_str_int_value", str, self, int, base)
  def __pyc_int__(self):
    return self.__pyc_int_base__(10)
  def __pyc_float__(self):
    if not __pyc_c_call__(int, "_CG_str_float_ok", str, self):
      raise ValueError("could not convert string to float: " + self.__repr__())
    return __pyc_c_call__(float, "_CG_str_float_value", str, self)
  def __pyc_ord__(self):
    return __pyc_c_call__(int, "_CG_ord", str, self)
  def __pyc_tobytes__(self):
    # bytes(some_str): same reinterpretation as encode() below (the
    # bytes(x) builtin call intercepts to x.__pyc_tobytes__(), mirroring
    # str(x)/list(x)'s existing dispatch).
    return self.encode()
  def encode(self, encoding="utf-8"):
    # ASCII/latin-1-safe byte-for-byte reinterpretation of the same
    # underlying buffer as bytes -- not real codec-aware encoding.
    # `encoding` is accepted for call-site compatibility and otherwise
    # ignored. Mirrors bytes.decode()'s identity cast the other way.
    return __pyc_c_call__(bytes, "_CG_string_identity", str, self)
  # The reflected fallback for the operators str does not define, as
  # object's (00_runtime.py): `"dir" / path` calls path.__rtruediv__.
  def __sub__(self, x):
    return x.__rsub__(self)
  def __truediv__(self, x):
    return x.__rtruediv__(self)
  def __floordiv__(self, x):
    return x.__rfloordiv__(self)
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
  def __mul__(self, l):
    return __pyc_c_call__(str, "_CG_string_mult", str, self, int, l)
  def __rmul__(self, l):
    # `n * self` (n an int): string repetition is commutative, so
    # reuse __mul__ (mirrors list.__rmul__, issue 025 R1).
    return self.__mul__(l)
  def __hash__(self):
    return __pyc_c_call__(int, "_CG_str_hash", str, self)
  def __eq__(self, x):
    # CPython: a str never equals a non-str (`"a" == 1` is False). Passing
    # the other operand to _CG_str_eq as a str compiled to a run-time
    # "C call argument type mismatch" abort. isinstance folds per contour.
    if isinstance(x, str):
      return __pyc_c_call__(bool, "_CG_str_eq", str, self, str, x)
    return False
  def __ne__(self, x):
    if isinstance(x, str):
      return __pyc_c_call__(bool, "_CG_str_ne", str, self, str, x)
    return True
  def __lt__(self, x):
    return __pyc_c_call__(bool, "_CG_str_lt", str, self, str, x)
  def __le__(self, x):
    return __pyc_c_call__(bool, "_CG_str_le", str, self, str, x)
  def __gt__(self, x):
    return __pyc_c_call__(bool, "_CG_str_gt", str, self, str, x)
  def __ge__(self, x):
    return __pyc_c_call__(bool, "_CG_str_ge", str, self, str, x)
  # issues/168, 201: a format the frontend could not read. Its arguments
  # render themselves (__pyc_any_type__.__pyc_fmtarg__). A constant format's
  # arguments are already converted, and the frontend sends __pyc_mod__.
  #
  # No list is built here: before the types converge, an `x % 2` whose x may be
  # a str reaches this body, and a list made in it then shares a contour with
  # the program's own, which splits them for good (sunfish; ifa/170).
  def __mod__(self, t):
    e = __pyc_c_call__(int, "_CG_fmt_error", str, self)
    if e == 1:
      raise ValueError("incomplete format")
    if e == 2:
      raise ValueError("incomplete format key")
    if e:
      c = self[e - 3]
      raise ValueError("unsupported format character '" + c + "' (" + hex(ord(c)) + ") at index " + str(e - 3))
    f = self
    s = __pyc_c_call__(str, "_CG_fmt_star_format", str, self)
    if len(s):
      s = t.__pyc_fmtall__(s)
      if __pyc_exc__ is not None:
        return ""
      f = __pyc_c_call__(str, "_CG_fmt_fill", str, self, str, s)
    if __pyc_c_call__(int, "_CG_fmt_has_key", str, f):
      return t.__pyc_fmtmap__(f)
    return t.__pyc_fmtall__(f)
  def __pyc_mod__(self, t):
    return __pyc_primitive__(__pyc_symbol__("__pyc_format_string__"), self, t)
  def __pyc_fmtchar__(self):
    if len(self) != 1:
      raise TypeError("%c requires int or char")
    return self
  # CPython's fallback for a type with no in-place method: `x op= y` is
  # `x = x op y`. Issue 034 synthesizes it for record classes only, so a
  # builtin value type spells it out (rdb's `basis &= MatchRule(...)`).
  def __imul__(self, x):
    return self.__mul__(x)
  def __imod__(self, x):
    return self.__mod__(x)
  def __format__(self, spec):
    # issues/006: PEP 3101 format-spec mini-language, see int.__format__.
    return __pyc_c_call__(str, "_CG_format_str_spec", str, self, str, spec)
  # issues/196: str.format on a receiver that is not a literal (a literal's
  # is lowered at compile time, python_ifa_build_if1.cc's
  # lower_literal_format, where each argument keeps its own type). Here
  # every argument comes through one `*args` tuple, so arguments of one
  # type format and a mix of types is refused by the analysis rather than
  # boxed. Keyword arguments are not accepted, so a named field raises
  # KeyError, as CPython does when none is passed. Errors are CPython's.
  def format(self, *args):
    out = []
    n = len(self)
    i = 0
    auto = 0
    numbering = 0  # 1 automatic, 2 manual
    while i < n:
      c = self[i]
      if c == "}":
        if i + 1 < n and self[i + 1] == "}":
          out.append("}")
          i += 2
          continue
        raise ValueError("Single '}' encountered in format string")
      if c != "{":
        out.append(c)
        i += 1
        continue
      if i + 1 < n and self[i + 1] == "{":
        out.append("{")
        i += 2
        continue
      if i + 1 == n:
        raise ValueError("Single '{' encountered in format string")
      name, conv, spec, i, err = self.__pyc_format_field__(i)
      if err != "":
        raise ValueError(err)
      if name == "":
        if numbering == 2:
          raise ValueError("cannot switch from manual field specification to automatic field numbering")
        numbering = 1
        idx = auto
        auto += 1
      elif name.isdigit():
        if numbering == 1:
          raise ValueError("cannot switch from automatic field numbering to manual field specification")
        numbering = 2
        idx = int(name)
      elif "." in name or "[" in name:
        raise ValueError("pyc: attribute or index access in a str.format field of a non-literal format string is not supported")
      else:
        raise __pyc_key_error__(repr(name))  # the convention: args is one string (dict.__getitem__)
      if idx >= len(args):
        raise IndexError("Replacement index " + str(idx) + " out of range for positional args tuple")
      if "{" in spec:
        raise ValueError("pyc: a nested field in the format spec of a non-literal format string is not supported")
      v = args[idx]
      if conv != "" and conv != "r" and conv != "s" and conv != "a":
        raise ValueError("Unknown conversion specifier " + conv)
      t = __pyc_format_value__(v, conv, spec)
      if __pyc_exc__ is not None:
        return ""
      out.append(t)
    return "".join(out)
  # One replacement field of format()/format_map(), whose "{" is at i:
  # its name, conversion, spec, the position after its "}", and an error, or
  # "". Returned, not raised: library code does not propagate an exception
  # out of a call (emit_exc_check), so the caller raises it.
  def __pyc_format_field__(self, i):
    n = len(self)
    j = i + 1
    while j < n and self[j] != "}" and self[j] != "!" and self[j] != ":":
      if self[j] == "{":
        return ("", "", "", n, "unexpected '{' in field name")
      j += 1
    name = self[i + 1:j]
    conv = ""
    if j < n and self[j] == "!":
      if j + 1 >= n:
        return ("", "", "", n, "end of string while looking for conversion specifier")
      conv = self[j + 1]
      j += 2
      if j < n and self[j] != ":" and self[j] != "}":
        return ("", "", "", n, "expected ':' after conversion specifier")
    spec = ""
    if j < n and self[j] == ":":
      k = j + 1
      depth = 0
      while k < n and (self[k] != "}" or depth):
        if self[k] == "{":
          depth += 1
        elif self[k] == "}":
          depth -= 1
        k += 1
      spec = self[j + 1:k]
      j = k
    if j >= n:
      return ("", "", "", n, "expected '}' before end of string")
    return (name, conv, spec, j + 1, "")
  # Each field names a key of `mapping`; its values are of one type, as any
  # dict's are.
  def format_map(self, mapping):
    out = []
    n = len(self)
    i = 0
    while i < n:
      c = self[i]
      if c == "}":
        if i + 1 < n and self[i + 1] == "}":
          out.append("}")
          i += 2
          continue
        raise ValueError("Single '}' encountered in format string")
      if c != "{":
        out.append(c)
        i += 1
        continue
      if i + 1 < n and self[i + 1] == "{":
        out.append("{")
        i += 2
        continue
      if i + 1 == n:
        raise ValueError("Single '{' encountered in format string")
      name, conv, spec, i, err = self.__pyc_format_field__(i)
      if err != "":
        raise ValueError(err)
      if name == "" or name.isdigit():
        raise ValueError("Format string contains positional fields")
      if "." in name or "[" in name:
        raise ValueError("pyc: attribute or index access in a str.format field of a non-literal format string is not supported")
      if "{" in spec:
        raise ValueError("pyc: a nested field in the format spec of a non-literal format string is not supported")
      v = mapping[name]
      if __pyc_exc__ is not None:
        return ""
      if conv != "" and conv != "r" and conv != "s" and conv != "a":
        raise ValueError("Unknown conversion specifier " + conv)
      t = __pyc_format_value__(v, conv, spec)
      if __pyc_exc__ is not None:
        return ""
      out.append(t)
    return "".join(out)
  def join(self, seq):
    # issues/050: collect once (`seq` may be a generator), then join in one
    # allocation, as bytes.join does. Pairwise `r = r + x` was O(n^2):
    # 400 000 one-char parts took over a minute.
    parts = []
    for x in seq:
      parts.append(x)
    return __pyc_c_call__(str, "_CG_string_join", str, self, list, parts)
  def lower(self):
    # ASCII case maps, one allocation each (issues/050).
    return __pyc_c_call__(str, "_CG_str_lower", str, self)
  def upper(self):
    return __pyc_c_call__(str, "_CG_str_upper", str, self)
  def isupper(self):
    # ASCII-only, matching upper()/lower() above. CPython: True iff
    # every cased character is uppercase AND at least one cased
    # character exists (digits/punctuation don't count either way).
    n = len(self)
    has_cased = False
    i = 0
    while i < n:
      o = ord(self[i])
      if o >= 97 and o <= 122:
        return False
      if o >= 65 and o <= 90:
        has_cased = True
      i += 1
    return has_cased
  def islower(self):
    # issues/118: the mirror of isupper above, and missing until now --
    # calling it produced "getter not resolved" at runtime, with only an
    # opaque "illegal call argument type expression" at compile time to
    # go on. ASCII-only, like every other case method here.
    n = len(self)
    has_cased = False
    i = 0
    while i < n:
      o = ord(self[i])
      if o >= 65 and o <= 90:
        return False
      if o >= 97 and o <= 122:
        has_cased = True
      i += 1
    return has_cased
  def isspace(self):
    # issues/118. CPython: True iff the string is non-empty and every
    # character is whitespace. The set here is ASCII whitespace: space,
    # \t, \n, \v, \f, \r.
    n = len(self)
    if n == 0:
      return False
    i = 0
    while i < n:
      o = ord(self[i])
      if o != 32 and (o < 9 or o > 13):
        return False
      i += 1
    return True
  def swapcase(self):
    # issues/118. ASCII-only, consistent with upper()/lower().
    return __pyc_c_call__(str, "_CG_str_swapcase", str, self)
  def __contains__(self, x):
    return __pyc_c_call__(int, "_CG_str_find", str, self, str, x, int, 0, int, len(self)) >= 0
  def __pyc_substr__(self, i, j):
    # self[i:j] for non-negative i, j, in one allocation (issues/050; it
    # was a char-by-char concat).
    return __pyc_c_call__(str, "_CG_str_substr", str, self, int, i, int, j)
  # strip/lstrip/rstrip share one scanner. The default `chars` is the
  # ASCII part of str.isspace() (what CPython's None means), so the
  # parameter is always a str and there is no None union. go reads
  # `readline().rstrip('\n')` (issues/025).
  def __pyc_strip_from__(self, chars, i, n):
    m = len(chars)
    while i < n:
      c = self[i]
      k = 0
      while k < m and chars[k] != c:
        k += 1
      if k == m:
        break
      i += 1
    return i
  def __pyc_strip_to__(self, chars, i, j):
    m = len(chars)
    while j > i:
      c = self[j - 1]
      k = 0
      while k < m and chars[k] != c:
        k += 1
      if k == m:
        break
      j -= 1
    return j
  def strip(self, chars=" \t\n\r\x0b\x0c\x1c\x1d\x1e\x1f"):
    n = len(self)
    i = self.__pyc_strip_from__(chars, 0, n)
    return self.__pyc_substr__(i, self.__pyc_strip_to__(chars, i, n))
  def lstrip(self, chars=" \t\n\r\x0b\x0c\x1c\x1d\x1e\x1f"):
    n = len(self)
    return self.__pyc_substr__(self.__pyc_strip_from__(chars, 0, n), n)
  def rstrip(self, chars=" \t\n\r\x0b\x0c\x1c\x1d\x1e\x1f"):
    return self.__pyc_substr__(0, self.__pyc_strip_to__(chars, 0, len(self)))
  def split(self, sep=None, maxsplit=-1):
    # sep=None: runs of whitespace, no empty tokens (Python
    # semantics). String sep: split on every occurrence, empty
    # tokens included. maxsplit >= 0 caps the number of splits; the
    # rest of the string is the last token, as in CPython (with
    # sep=None it keeps its trailing whitespace). rdb's
    # `action.split('=', 1)`. NOTE calling BOTH forms in one
    # program hits the two-default-shapes contour union (issue 025
    # round-3 notes) -- one form per program.
    r = []
    n = len(self)
    if sep is None:
      i = 0
      while i < n:
        while i < n and (self[i] == " " or self[i] == "\t" or self[i] == "\n" or self[i] == "\r"):
          i += 1
        if i >= n:
          break
        if maxsplit >= 0 and len(r) == maxsplit:
          r.append(self.__pyc_substr__(i, n))
          break
        j = i
        while j < n and not (self[j] == " " or self[j] == "\t" or self[j] == "\n" or self[j] == "\r"):
          j += 1
        r.append(self.__pyc_substr__(i, j))
        i = j
      return r
    m = len(sep)
    if m == 0:
      raise ValueError("empty separator")
    start = 0
    while maxsplit < 0 or len(r) < maxsplit:
      k = self.find(sep, start)
      if k < 0:
        break
      r.append(self.__pyc_substr__(start, k))
      start = k + m
    r.append(self.__pyc_substr__(start, n))
    return r
  def rsplit(self, sep=None, maxsplit=-1):
    # split from the right: maxsplit counts splits from the end, and
    # with sep=None the unsplit head keeps its leading whitespace.
    # Built right to left, then reversed.
    r = []
    if sep is None:
      j = len(self)
      while j > 0:
        while j > 0 and (self[j - 1] == " " or self[j - 1] == "\t" or self[j - 1] == "\n" or self[j - 1] == "\r"):
          j -= 1
        if j <= 0:
          break
        if maxsplit >= 0 and len(r) == maxsplit:
          r.append(self.__pyc_substr__(0, j))
          break
        i = j
        while i > 0 and not (self[i - 1] == " " or self[i - 1] == "\t" or self[i - 1] == "\n" or self[i - 1] == "\r"):
          i -= 1
        r.append(self.__pyc_substr__(i, j))
        j = i
      r.reverse()
      return r
    m = len(sep)
    if m == 0:
      raise ValueError("empty separator")
    end = len(self)
    while maxsplit < 0 or len(r) < maxsplit:
      k = self.rfind(sep, 0, end)
      if k < 0:
        break
      r.append(self.__pyc_substr__(k + m, end))
      end = k
    r.append(self.__pyc_substr__(0, end))
    r.reverse()
    return r
  def startswith(self, prefix, start=0, end=None):
    # A tuple of prefixes is any of them. The tuple used to be compared with
    # the string element by element, a silent False (issues/207).
    if isinstance(prefix, tuple):
      for p in prefix:
        if self.__pyc_startswith__(p, start, end):
          return True
      return False
    return self.__pyc_startswith__(prefix, start, end)
  def __pyc_startswith__(self, x, start, end):
    if not isinstance(x, str):
      raise TypeError("startswith first arg must be str or a tuple of str")
    n = len(self)
    i = start
    if i < 0:
      i += n
      if i < 0:
        i = 0
    e = n
    if end is not None:
      e = end
      if e < 0:
        e += n
      if e > n:
        e = n
    m = len(x)
    if i + m > e:
      return False
    return __pyc_c_call__(int, "_CG_str_find", str, self, str, x, int, i, int, i + m) >= 0
  def endswith(self, prefix, start=0, end=None):
    # A tuple of prefixes is any of them. The tuple used to be compared with
    # the string element by element, a silent False (issues/207).
    if isinstance(prefix, tuple):
      for p in prefix:
        if self.__pyc_endswith__(p, start, end):
          return True
      return False
    return self.__pyc_endswith__(prefix, start, end)
  def __pyc_endswith__(self, x, start, end):
    if not isinstance(x, str):
      raise TypeError("endswith first arg must be str or a tuple of str")
    n = len(self)
    i = start
    if i < 0:
      i += n
      if i < 0:
        i = 0
    e = n
    if end is not None:
      e = end
      if e < 0:
        e += n
      if e > n:
        e = n
    m = len(x)
    if i + m > e:
      return False
    return __pyc_c_call__(int, "_CG_str_find", str, self, str, x, int, e - m, int, e) >= 0
  def removeprefix(self, prefix):
    if self.__pyc_startswith__(prefix, 0, None):
      return self.__pyc_substr__(len(prefix), len(self))
    return self
  def removesuffix(self, suffix):
    if self.__pyc_endswith__(suffix, 0, None):
      return self.__pyc_substr__(0, len(self) - len(suffix))
    return self
  def partition(self, sep):
    m = len(sep)
    if m == 0:
      raise ValueError("empty separator")
    k = self.find(sep)
    if k < 0:
      return (self, "", "")
    return (self.__pyc_substr__(0, k), sep, self.__pyc_substr__(k + m, len(self)))
  def rpartition(self, sep):
    m = len(sep)
    if m == 0:
      raise ValueError("empty separator")
    k = self.rfind(sep)
    if k < 0:
      return ("", "", self)
    return (self.__pyc_substr__(0, k), sep, self.__pyc_substr__(k + m, len(self)))
  # ASCII, like every case method here: lower() and casefold() differ only
  # on non-ASCII characters (issues/203).
  def casefold(self):
    return self.lower()
  # Uppercase after an uncased character, lowercase after a cased one.
  def title(self):
    out = []
    prev_cased = False
    for c in self:
      o = ord(c)
      if (o >= 65 and o <= 90) or (o >= 97 and o <= 122):
        if prev_cased:
          out.append(c.lower())
        else:
          out.append(c.upper())
        prev_cased = True
      else:
        out.append(c)
        prev_cased = False
    return "".join(out)
  # The two-argument form, a table of code point -> code point as CPython's.
  # The third argument's None values have no unboxed representation beside
  # the ints, and the one-argument form copies a dict the caller can build.
  @staticmethod
  def maketrans(x, y):
    if len(x) != len(y):
      raise ValueError("the first two maketrans arguments must have equal length")
    d = dict()
    i = 0
    while i < len(x):
      d[ord(x[i])] = ord(y[i])
      i += 1
    return d
  # A table value is a code point, a str, or None to delete the character:
  # each type gives its own text, so no variable here holds all three.
  def translate(self, table):
    out = []
    for c in self:
      k = ord(c)
      if k in table:
        out.append(table[k].__pyc_translated__())
      else:
        out.append(c)
    return "".join(out)
  def find(self, sub, start=0, end=None):
    # CPython's optional start/end, normalized like a slice (lz2's
    # `c.find(c[fr:to], 0, fr)` resolved to nothing without them, and
    # every value downstream of it went untyped).
    n = len(self)
    i = start
    if i < 0:
      i += n
      if i < 0:
        i = 0
    e = n
    if end is not None:
      e = end
      if e < 0:
        e += n
      if e > n:
        e = n
    return __pyc_c_call__(int, "_CG_str_find", str, self, str, sub, int, i, int, e)
  def index(self, sub, start=0, end=None):
    # str had no .index() at all -- only find() -- so `s.index(x)`
    # fell through to whatever OTHER class's .index() dispatch
    # resolved to (sudoku2.py's `lines[row].index(str(digit))`,
    # `lines[row]` a str, landed in list.index's body treating the
    # string as a list, corrupting the receiver's inferred type
    # program-wide). Unlike list.index()'s "-1 instead of raising"
    # (chosen before issue 011's exception support existed), str.index
    # matches CPython exactly: raises ValueError on a missing
    # substring, since callers rely on catching it (sudoku2.py's
    # `except ValueError: pass` around exactly this call).
    i = self.find(sub, start, end)
    if i < 0:
      raise ValueError("substring not found")
    return i
  def rfind(self, sub, start=0, end=None):
    # issues/197: str had no rfind. Bounds normalized exactly as find's.
    n = len(self)
    i = start
    if i < 0:
      i += n
      if i < 0:
        i = 0
    e = n
    if end is not None:
      e = end
      if e < 0:
        e += n
      if e > n:
        e = n
    return __pyc_c_call__(int, "_CG_str_rfind", str, self, str, sub, int, i, int, e)
  def rindex(self, sub, start=0, end=None):
    i = self.rfind(sub, start, end)
    if i < 0:
      raise ValueError("substring not found")
    return i
  def replace(self, old, new):
    # issues/050: one pass, one allocation. Also CPython's empty-`old`
    # case, which the old loop answered with `self` unchanged.
    return __pyc_c_call__(str, "_CG_str_replace", str, self, str, old, str, new)
  def count(self, sub, start=0, end=None):
    # CPython's optional start/end, normalized like a slice; an empty `sub`
    # counts the len+1 positions in [start, end], none if start is past it.
    n = len(self)
    i = start
    if i < 0:
      i += n
      if i < 0:
        i = 0
    if end is not None:
      e = end
      if e < 0:
        e += n
        if e < 0:
          e = 0
      if e < n:
        n = e
    m = len(sub)
    if m == 0:
      if i > n:
        return 0
      return n - i + 1
    c = 0
    while i + m <= n:
      k = 0
      while k < m and self[i + k] == sub[k]:
        k += 1
      if k == m:
        c += 1
        i += m
      else:
        i += 1
    return c
  # The ASCII classes, as CPython's. A non-ASCII character reaches these as
  # its UTF-8 bytes, each >= 128, and counts as none of the classes, so
  # "\u00e9".isalpha() is False where CPython's is True (issues/203).
  # isascii is exact: UTF-8 is ASCII exactly when every byte is < 128.
  def __pyc_all_ord__(self, lo1, hi1, lo2, hi2, lo3, hi3):
    n = len(self)
    if n == 0:
      return False
    i = 0
    while i < n:
      o = ord(self[i])
      if not ((lo1 <= o and o <= hi1) or (lo2 <= o and o <= hi2) or (lo3 <= o and o <= hi3)):
        return False
      i += 1
    return True
  def isalpha(self):
    return self.__pyc_all_ord__(65, 90, 97, 122, 1, 0)
  def isalnum(self):
    return self.__pyc_all_ord__(65, 90, 97, 122, 48, 57)
  def isdecimal(self):
    return self.__pyc_all_ord__(48, 57, 1, 0, 1, 0)
  def isnumeric(self):
    return self.__pyc_all_ord__(48, 57, 1, 0, 1, 0)
  def isprintable(self):
    if len(self) == 0:
      return True
    return self.__pyc_all_ord__(32, 126, 1, 0, 1, 0)
  def isascii(self):
    if len(self) == 0:
      return True
    return self.__pyc_all_ord__(0, 127, 1, 0, 1, 0)
  def isidentifier(self):
    n = len(self)
    if n == 0:
      return False
    i = 0
    while i < n:
      c = self[i]
      if not (c == "_" or c.isalpha() or (i > 0 and c.isdigit())):
        return False
      i += 1
    return True
  # CPython's: uppercase only after an uncased character, lowercase only
  # after a cased one, and at least one cased character.
  def istitle(self):
    cased = False
    prev_cased = False
    for c in self:
      if c.isupper():
        if prev_cased:
          return False
        prev_cased = True
        cased = True
      elif c.islower():
        if not prev_cased:
          return False
        prev_cased = True
        cased = True
      else:
        prev_cased = False
    return cased
  def isdigit(self):
    n = len(self)
    if n == 0:
      return False
    i = 0
    while i < n:
      o = ord(self[i])
      if o < 48 or o > 57:
        return False
      i += 1
    return True
  # CPython's line boundaries: \n, \r, \r\n, \v, \f and \x1c-\x1e (and
  # \x85, \u2028, \u2029, which a UTF-8 byte str cannot see one at a time,
  # issues/203). keepends keeps each line's boundary. This split on \n and
  # \r only and had no keepends.
  def splitlines(self, keepends=False):
    r = []
    n = len(self)
    i = 0
    start = 0
    while i < n:
      o = ord(self[i])
      if o == 10 or o == 13 or o == 11 or o == 12 or o == 28 or o == 29 or o == 30:
        end = i
        if o == 13 and i + 1 < n and self[i + 1] == "\n":
          i += 1
        i += 1
        if keepends:
          r.append(self.__pyc_substr__(start, i))
        else:
          r.append(self.__pyc_substr__(start, end))
        start = i
      else:
        i += 1
    if start < n:
      r.append(self.__pyc_substr__(start, n))
    return r
  # CPython's: a tab advances to the next multiple of tabsize, and the
  # column restarts after \n or \r.
  def expandtabs(self, tabsize=8):
    out = []
    col = 0
    for c in self:
      if c == "\t":
        if tabsize > 0:
          k = tabsize - col % tabsize
          out.append(" " * k)
          col += k
      elif c == "\n" or c == "\r":
        out.append(c)
        col = 0
      else:
        out.append(c)
        col += 1
    return "".join(out)
  def rjust(self, width, fillchar=" "):
    pad = width - len(self)
    if pad <= 0:
      return self
    return (fillchar * pad) + self
  # CPython's: the zeros go after a leading sign ("-7".zfill(3) is "-07").
  def zfill(self, width):
    pad = width - len(self)
    if pad <= 0:
      return self
    if len(self) and (self[0] == "-" or self[0] == "+"):
      return self[0] + ("0" * pad) + self[1:]
    return ("0" * pad) + self
  def ljust(self, width, fillchar=" "):
    pad = width - len(self)
    if pad <= 0:
      return self
    return self + (fillchar * pad)
  def center(self, width, fillchar=" "):
    pad = width - len(self)
    if pad <= 0:
      return self
    # CPython's rule: the odd space goes left when the width is odd too.
    left = pad // 2 + (pad & width & 1)
    right = pad - left
    return (fillchar * left) + self + (fillchar * right)

# One str.format()/format_map() field's text.
def __pyc_format_value__(v, conv, spec):
  if conv == "":
    if spec != "":
      return v.__format__(spec)
    return v.__str__()
  if conv == "r":
    s = v.__repr__()
  elif conv == "a":
    s = __pyc_fmt_ascii__(v.__repr__())
  else:
    s = v.__str__()
  if spec != "":
    s = s.__format__(spec)
  return s
