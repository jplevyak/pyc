class __dict_iter__:
  _keys = []
  _len = 0
  _pos = 0
  def __iter__(self):
    # Iterators are self-iterable (Python protocol) -- lets
    # `for x in it:` consume an already-made iterator (functools
    # .reduce, issue 025).
    return self
  def __init__(self, keys, n):
    # ifa/issues/045 (same lever __list_iter__/range already use,
    # __pyc__/04_sequence.py and 05_builtins.py): this class is
    # SHARED program-wide -- every dict's .keys()/.values() call
    # constructs one, so `_keys`'s field type is inherently the union
    # of every calling dict's key/value type, unless something splits
    # them apart. __pyc_clone_constants__ on the ctor param puts this
    # class on the clone_methods_per_cs track (gen_class_pyda): each
    # creating contour gets its OWN iterator CS, and
    # __pyc_more__/__next__/__contains__ split per receiver CS too --
    # without it, self.mapSocks.keys() (int-keyed) and headers.keys()
    # (str-keyed) share one CreationSet whose _keys unions int64 and
    # str across BOTH, unrelated dicts (found via
    # shedskin_examples/webserver/webserver.py: removing the class-
    # body defaults below, mirroring issue 076's dict/set fix, was
    # tried first and made this WORSE -- that fix's premise doesn't
    # hold here, since this union is a genuine cross-instance one, not
    # a same-instance class-body-vs-__init__ artifact).
    self._keys = keys
    self._len = n
    self._pos = 0
  def __pyc_more__(self):
    # ifa/175, for a field-held bound: `_pos` cannot carry an empty
    # dict's fact -- `__next__`'s `+= 1` widens it once the body is live,
    # and the loop feeds itself. `_len` is never written after __init__,
    # and `!=` clones constants, so an empty dict folds to False here.
    return self._len != 0 and self._pos < self._len
  def __next__(self):
    self._pos += 1
    return self._keys[self._pos - 1]
  def __pyc_tolist__(self):
    # `list(d.keys())`/`list(d.values())` (both share this class --
    # plcfrs.py's `list(C.values())`) route through list()'s generic
    # __pyc_tolist__ dispatch (python_ifa_build_if1.cc), which no
    # plain iterator class defined before now -- consumes any
    # remaining items via the existing __pyc_more__/__next__ protocol
    # rather than reading `_keys` directly, so a partially-consumed
    # iterator still yields only what's left (matching real Python).
    r = []
    while self.__pyc_more__():
      r = r.append(self.__next__())
    return r
  def __contains__(self, key):
    # `x in d.keys()` / `x in d.values()`: python_ifa_build_if1.cc
    # lowers `in` unconditionally to a direct __contains__ dispatch on
    # the right operand (no fallback to the general iterable
    # protocol when __contains__ is absent), and this class had none
    # -- the dispatch could never resolve, degrading to "no type"
    # (webserver.py's `s in self.mapSocks.keys()`). Linear scan,
    # matching dict.__contains__'s own style below -- this is a
    # snapshot, not CPython's O(1) hash-backed view.
    i = 0
    while self._len != 0 and i < self._len:
      if self._keys[i] == key:
        return True
      i += 1
    return False

class __dict_items_iter__:
  _keys = []
  _vals = []
  _len = 0
  _pos = 0
  def __iter__(self):
    return self
  def __init__(self, keys, vals, n):
    # ifa/issues/045: same lever, same rationale as __dict_iter__'s
    # own __init__ above (this class is shared across every dict's
    # .items() call the same way).
    self._keys = keys
    self._vals = vals
    self._len = n
    self._pos = 0
  def __pyc_more__(self):
    return self._len != 0 and self._pos < self._len
  def __next__(self):
    self._pos += 1
    return (self._keys[self._pos - 1], self._vals[self._pos - 1])
  def __pyc_tolist__(self):
    # `list(d.items())` (sunfish.py) -- same rationale as
    # __dict_iter__.__pyc_tolist__ above.
    r = []
    while self.__pyc_more__():
      r = r.append(self.__next__())
    return r
  def __contains__(self, item):
    # `(k, v) in d.items()` -- same gap/rationale as
    # __dict_iter__.__contains__ above.
    i = 0
    while self._len != 0 and i < self._len:
      if self._keys[i] == item[0] and self._vals[i] == item[1]:
        return True
      i += 1
    return False

# issues/240: d.keys(), d.values() and d.items(). Each holds the dict and reads
# its storage when asked, so it can be walked again and sees later changes. They
# read `_keys` and call dict's own methods, not the receiver's, as CPython's do:
# a subclass's `__contains__` may itself ask `key in self.keys()`.
#
# keys and items are sets to the operators. As for `set`, the other operand of a
# comparison must be a set or a view (`__pyc_set_len__`); of `& | - ^`, any
# iterable.
#
# `_k` and `_v` are never read. dict and its subclasses are one family, so a view
# of a dict and one of a defaultdict may share a `_d`; the lists' own types are
# what tells the analysis that the two hold different things.
class __dict_keys__:
  def __init__(self, d):
    self._d = d
    self._k = d._keys
  def __len__(self):
    return self._d._len
  def __pyc_set_len__(self):
    return self._d._len
  def __pyc_to_bool__(self):
    return self._d._len != 0
  def __iter__(self):
    return __dict_iter__(self._d._keys, self._d._len)
  def __pyc_tolist__(self):
    return dict.__pyc_tolist__(self._d)
  def __contains__(self, key):
    return dict.__contains__(self._d, key)
  def __pyc_reversed__(self):
    r = self.__pyc_tolist__()
    r.reverse()
    return r
  def __eq__(self, other):
    return self.__len__() == other.__pyc_set_len__() and self.__le__(other)
  def __ne__(self, other):
    return not self.__eq__(other)
  def __le__(self, other):
    if self.__len__() > other.__pyc_set_len__():
      return False
    for x in self:
      if not other.__contains__(x):
        return False
    return True
  def __lt__(self, other):
    return self.__len__() < other.__pyc_set_len__() and self.__le__(other)
  def __ge__(self, other):
    return other.__le__(self)
  def __gt__(self, other):
    return other.__lt__(self)
  def isdisjoint(self, other):
    for x in other:
      if self.__contains__(x):
        return False
    return True
  def __and__(self, other):
    r = set()
    for x in other:
      if self.__contains__(x):
        r.add(x)
    return r
  def __or__(self, other):
    r = set()
    for x in self:
      r.add(x)
    for x in other:
      r.add(x)
    return r
  def __sub__(self, other):
    r = set()
    for x in self:
      r.add(x)
    for x in other:
      r.discard(x)
    return r
  def __xor__(self, other):
    r = set()
    for x in self:
      r.add(x)
    for x in __pyc_set_from_iterable__(set(), other):
      if r.__contains__(x):
        r.discard(x)
      else:
        r.add(x)
    return r
  def __str__(self):
    return self.__repr__()
  def __repr__(self):
    return self._d.__pyc_view_prefix__() + "_keys(" + self.__pyc_tolist__().__repr__() + ")"

class __dict_values__:
  def __init__(self, d):
    self._d = d
    self._v = d._vals
  def __len__(self):
    return self._d._len
  def __pyc_to_bool__(self):
    return self._d._len != 0
  def __iter__(self):
    return __dict_iter__(self._d._vals, self._d._len)
  def __pyc_tolist__(self):
    r = []
    i = 0
    while self._d._len != 0 and i < self._d._len:
      r = r.append(self._d._vals[i])
      i += 1
    return r
  def __contains__(self, value):
    i = 0
    while self._d._len != 0 and i < self._d._len:
      if self._d._vals[i] == value:
        return True
      i += 1
    return False
  def __pyc_reversed__(self):
    r = self.__pyc_tolist__()
    r.reverse()
    return r
  def __str__(self):
    return self.__repr__()
  def __repr__(self):
    return self._d.__pyc_view_prefix__() + "_values(" + self.__pyc_tolist__().__repr__() + ")"

class __dict_items__:
  def __init__(self, d):
    self._d = d
    self._k = d._keys
    self._v = d._vals
  def __len__(self):
    return self._d._len
  def __pyc_set_len__(self):
    return self._d._len
  def __pyc_to_bool__(self):
    return self._d._len != 0
  def __iter__(self):
    return __dict_items_iter__(self._d._keys, self._d._vals, self._d._len)
  def __pyc_tolist__(self):
    r = []
    i = 0
    while self._d._len != 0 and i < self._d._len:
      r = r.append((self._d._keys[i], self._d._vals[i]))
      i += 1
    return r
  def __contains__(self, item):
    if not dict.__contains__(self._d, item[0]):
      return False
    return dict.__getitem__(self._d, item[0]) == item[1]
  def __pyc_reversed__(self):
    r = self.__pyc_tolist__()
    r.reverse()
    return r
  def __eq__(self, other):
    return self.__len__() == other.__pyc_set_len__() and self.__le__(other)
  def __ne__(self, other):
    return not self.__eq__(other)
  def __le__(self, other):
    if self.__len__() > other.__pyc_set_len__():
      return False
    for x in self:
      if not other.__contains__(x):
        return False
    return True
  def __lt__(self, other):
    return self.__len__() < other.__pyc_set_len__() and self.__le__(other)
  def __ge__(self, other):
    return other.__le__(self)
  def __gt__(self, other):
    return other.__lt__(self)
  def isdisjoint(self, other):
    for x in other:
      if self.__contains__(x):
        return False
    return True
  def __and__(self, other):
    r = set()
    for x in other:
      if self.__contains__(x):
        r.add(x)
    return r
  def __or__(self, other):
    r = set()
    for x in self:
      r.add(x)
    for x in other:
      r.add(x)
    return r
  def __sub__(self, other):
    r = set()
    for x in self:
      r.add(x)
    for x in other:
      r.discard(x)
    return r
  def __xor__(self, other):
    r = set()
    for x in self:
      r.add(x)
    for x in __pyc_set_from_iterable__(set(), other):
      if r.__contains__(x):
        r.discard(x)
      else:
        r.add(x)
    return r
  def __str__(self):
    return self.__repr__()
  def __repr__(self):
    return self._d.__pyc_view_prefix__() + "_items(" + self.__pyc_tolist__().__repr__() + ")"

class dict:
  def __pyc_type_name__(self):
    return "dict"
  @__pyc_metamethod__
  def __call__(cls, x):  # issues/269: see class str
    return dict(x)
  def __init__(self):
    # issues/017: without this, _keys/_vals/_len would need to be bare
    # class-body attributes -- shared (via the prototype-clone
    # instantiation model) across every dict instance until each one's
    # first write, exactly like Python's classic mutable-class-attribute
    # footgun. __new__() already calls __init__ fresh per instance, so
    # giving each instance its own list objects here, rather than a
    # class-body default, closes that gap.
    #
    # ifa/issues/076: _keys/_vals/_len are deliberately NOT also
    # declared as class-body defaults (`_keys = []` above the
    # constructor, as this class and 08_set.py's `set` both used to
    # have). Runtime correctness didn't depend on that pair existing --
    # __init__ always overwrites it before any instance is observable --
    # but pyc's flow analysis models a field's type as the UNION of every
    # setter that can reach it, not a temporal overwrite; a bare
    # class-body default is itself a setter (the prototype-clone step
    # copies it into every new instance before __init__ runs), so the
    # class-level default's type NEVER left the field's inferred type
    # even after __init__'s own fresh assignment landed. Confirmed root
    # cause of two dict literals with different key types
    # (`{1:1}`/`{"a":1}`) merging int/str into one union and hard-failing
    # the C build -- removing the redundant class-body defaults here
    # (keeping only __init__'s assignment, which was already the actual
    # fix for issue 017's runtime bug) resolves it. Corpus effect
    # verified net-positive, including recovering dijkstra2 (issue 075's
    # own target) from FAIL to compiling; see that issue's doc for the
    # one accepted trade-off (sudoku2, an already-fragile, unrelated
    # program shifted by the changed convergence timing).
    self._keys = []
    self._vals = []
    self._len = 0
    self._index = []
    self._mask = 0
  # issues/247: a loop over the storage tests `self._len != 0` first. It
  # folds to False for a dict that never gets an item (ifa/175), so the
  # body, whose keys have no type there, is dead. `i < self._len` alone
  # does not fold.
  # issues/118: a hash index over insertion-ordered storage -- the same
  # layout as `set` (__pyc__/08_set.py, which explains it): `_keys` /
  # `_vals` in insertion order, `_index` slot -> position + 1, `_mask`
  # 0 until the first insert. The probe is written out per method, never
  # a helper taking `key` (RUNTIME.md): a `_slot(self, key)` helper
  # merged every dict's key type into one contour and miscompiled
  # shedskin_examples/loop (issues/118's write-up).
  def __pyc_rehash__(self):
    # In place, in the container's OWN `_index` list, never a fresh
    # `[0] * cap`: that list would be created inside list.__mul__, one
    # creation point shared with every `[x] * n` in the program (a user's
    # `[0.0] * n` would make the index int|float), and a second list
    # creation point per container that separates a populated dict from
    # an empty one -- exposing the empty one's loop bodies, which FA
    # cannot yet prove dead (ifa/072; `print({})` next to `print(d)`).
    n = len(self._index)
    cap = n
    if cap < 8:
      cap = 8
    while cap < (self._len + 1) * 2 + 1:
      cap = cap * 2
    # Resized with the primitive list.append itself uses, whose result is
    # typed as the receiver's own contour (merge_in). NOT via append():
    # `self._keys`, `self._vals` and `self._index` are all appended to, so
    # when their element types coincide (an int-keyed, int-valued dict)
    # the three calls share one append contour, its return flows back
    # into all three fields, every list reaches every field, and the
    # partition that keeps them apart finds one group. And resize, like
    # append, may REALLOCATE, so its result must be stored.
    idx = self._index
    if cap != n:
      idx = __pyc_c_call__(__pyc_primitive__(__pyc_symbol__("merge_in"), idx, idx),
                           "_CG_list_resize",
                           list, idx,
                           int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), idx),
                           int, cap)
      self._index = idx
    j = 0
    while j < cap:
      idx[j] = 0
      j += 1
    m = cap - 1
    i = 0
    while i < self._len:
      h = self._keys[i].__hash__()
      s = (h ^ (h >> 4) ^ (h >> 11)) & m
      while idx[s]:
        s = (s + 1) & m
      i += 1
      idx[s] = i
    self._mask = m
  def __len__(self):
    return self._len
  def __getitem__(self, key):
    if self._mask:
      h = key.__hash__()
      m = self._mask
      s = (h ^ (h >> 4) ^ (h >> 11)) & m
      p = self._index[s]
      while p:
        if self._keys[p - 1] == key:
          return self._vals[p - 1]
        s = (s + 1) & m
        p = self._index[s]
    # A missing key goes to __missing__, as CPython's dict.__getitem__
    # does for a subclass that defines one; dict's own raises KeyError
    # (issues/175: this returned self._vals[0], garbage, silently).
    return self.__missing__(key)
  # CPython's dict has no __missing__ and raises in __getitem__ when the
  # receiver's class defines none. Dispatch on the receiver gives the same
  # answer statically: a subclass's __missing__ overrides this one.
  def __missing__(self, key):
    raise __pyc_key_error__(repr(key))
  def __setitem__(self, key, value):
    if (self._len + 1) * 2 > self._mask:
      self.__pyc_rehash__()
    h = key.__hash__()
    m = self._mask
    s = (h ^ (h >> 4) ^ (h >> 11)) & m
    p = self._index[s]
    while p:
      if self._keys[p - 1] == key:
        self._vals[p - 1] = value
        return self
      s = (s + 1) & m
      p = self._index[s]
    self._keys = self._keys.append(key)
    self._vals = self._vals.append(value)
    self._len = self._len + 1
    self._index[s] = self._len
    return self
  def __delitem__(self, key):
    if self._mask == 0:
      raise __pyc_key_error__(repr(key))
    h = key.__hash__()
    m = self._mask
    s = (h ^ (h >> 4) ^ (h >> 11)) & m
    p = self._index[s]
    while p:
      if self._keys[p - 1] == key:
        self._keys.__delitem__(p - 1)
        self._vals.__delitem__(p - 1)
        self._len = self._len - 1
        self.__pyc_rehash__()
        return None
      s = (s + 1) & m
      p = self._index[s]
    # A missing key raises, as CPython's: this returned None and deleted
    # nothing (issues/205).
    raise __pyc_key_error__(repr(key))
  def pop(self, key, *default):
    # shedskin_examples/sudoku5 (`cols.append(X.pop(j))`) needed this; the
    # class had none, so the call was unresolved. Removes and returns the
    # value, raising KeyError on a missing key as CPython does -- the
    # same contract str.index keeps with ValueError. The message is
    # repr(key) because that is what CPython's str(KeyError(key)) prints,
    # and pyc's BaseException.args is a str. `*default` rather than a
    # sentinel, as next()'s: each call shape is its own contour.
    if self._mask:
      h = key.__hash__()
      m = self._mask
      s = (h ^ (h >> 4) ^ (h >> 11)) & m
      p = self._index[s]
      while p:
        if self._keys[p - 1] == key:
          v = self._vals[p - 1]
          self._keys.__delitem__(p - 1)
          self._vals.__delitem__(p - 1)
          self._len = self._len - 1
          self.__pyc_rehash__()
          return v
        s = (s + 1) & m
        p = self._index[s]
    if default:
      return default[0]
    raise __pyc_key_error__(repr(key))
  # The last item inserted. No probe chain runs through its slot -- only a
  # later insert could have probed past it -- so the slot is simply cleared.
  def popitem(self):
    n = self._len
    if n == 0:
      raise __pyc_key_error__(repr("popitem(): dictionary is empty"))
    k = self._keys[n - 1]
    v = self._vals[n - 1]
    h = k.__hash__()
    m = self._mask
    s = (h ^ (h >> 4) ^ (h >> 11)) & m
    while self._index[s] != n:
      s = (s + 1) & m
    self._index[s] = 0
    self._keys.__delitem__(n - 1)
    self._vals.__delitem__(n - 1)
    self._len = n - 1
    return (k, v)
  @staticmethod
  def fromkeys(iterable, value=None):
    d = dict()
    for k in iterable:
      d[k] = value
    return d
  def __or__(self, other):
    r = self.copy()
    r.update(other)
    return r
  def __ior__(self, other):
    self.update(other)
    return self
  def setdefault(self, key, default=None):
    if (self._len + 1) * 2 > self._mask:
      self.__pyc_rehash__()
    h = key.__hash__()
    m = self._mask
    s = (h ^ (h >> 4) ^ (h >> 11)) & m
    p = self._index[s]
    while p:
      if self._keys[p - 1] == key:
        return self._vals[p - 1]
      s = (s + 1) & m
      p = self._index[s]
    self._keys = self._keys.append(key)
    self._vals = self._vals.append(default)
    self._len = self._len + 1
    self._index[s] = self._len
    return default

  def get(self, key, default=None):
    if self._mask:
      h = key.__hash__()
      m = self._mask
      s = (h ^ (h >> 4) ^ (h >> 11)) & m
      p = self._index[s]
      while p:
        if self._keys[p - 1] == key:
          return self._vals[p - 1]
        s = (s + 1) & m
        p = self._index[s]
    return default
  # ifa/issues/086: d.copy(), a SHALLOW copy: a new dict with its own
  # storage and the same key and value references (sudoku4's
  # `assign(values.copy(), s, d)`). __pyc_copy__ is copy.copy's hook, which
  # fell back to the copy primitive's one-level struct clone: the clone
  # shared _keys/_vals/_index with the original, so writing an existing
  # key through the copy changed the original too.
  # issues/182: the value `f(**self)` gives the callee's `**kw`.
  def __pyc_star_kwargs__(self):
    return self.copy()
  def copy(self):
    r = dict()
    r._keys = self._keys.__pyc_copy__()
    r._vals = self._vals.__pyc_copy__()
    r._len = self._len
    r._index = self._index.__pyc_copy__()
    r._mask = self._mask
    return r
  def __pyc_copy__(self):
    return self.copy()
  # d.clear() (sunfish's transposition tables): empty, with fresh storage,
  # exactly as __init__ leaves it.
  def clear(self):
    self._keys = []
    self._vals = []
    self._len = 0
    self._index = []
    self._mask = 0
  def update(self, other):
    # issues/178: a mapping or an iterable of pairs, as dict(x) takes.
    if other is None:
      return self
    return other.__pyc_dict_into__(self)
  # issues/178: dict(m) / d.update(m) of a dict copies its items. A class
  # of the user's that defines keys() gets the same method synthesized
  # (gen_class_pyda), and anything else is an iterable of pairs
  # (__pyc_any_type__, 00_runtime.py).
  def __pyc_dict_into__(self, d):
    return __pyc_dict_from_mapping__(d, self)
  def __iter__(self):
    return __dict_iter__(self._keys, self._len)
  def __pyc_tolist__(self):
    # issues/110: `list(d)` and `tuple(d)` iterate a dict's KEYS. Only
    # the two ITERATOR classes above defined __pyc_tolist__, never
    # `dict` itself, so `list(d)` aborted at runtime with "getter not
    # resolved" while `list(d.keys())` worked -- and `tuple(d)` was the
    # last hole in make_seq's iterable surface.
    #
    # Reads `_keys` directly rather than delegating to
    # `self.keys().__pyc_tolist__()`. A freshly built iterator is never
    # partially consumed, so the protocol loop buys nothing here, and
    # the extra call boundary is exactly what costs make_seq its source
    # CreationSets on a churning final pass (see CreationSet::seq_src).
    r = []
    i = 0
    while self._len != 0 and i < self._len:
      r = r.append(self._keys[i])
      i += 1
    return r
  # reversed(d): the keys, last inserted first, as CPython 3.8+.
  def __pyc_reversed__(self):
    r = []
    for k in self:
      r.append(k)
    r.reverse()
    return r
  # Live views, as CPython's (issues/240).
  def keys(self):
    return __dict_keys__(self)
  def values(self):
    return __dict_values__(self)
  def items(self):
    return __dict_items__(self)
  def __pyc_fmt_mapping__(self):
    return True
  def __pyc_fmtmap__(self, f):  # "%(key)s" % d
    r = __pyc_c_call__(str, "_CG_fmt_text", str, f, int, 0)
    n = __pyc_c_call__(int, "_CG_fmt_count", str, f)
    i = 0
    while i < n:
      s = __pyc_c_call__(str, "_CG_fmt_spec", str, f, int, i)
      if s[0] != "(":
        raise TypeError("not enough arguments for format string")
      k = s.rfind(")")
      if self._len == 0:
        raise __pyc_key_error__(repr(s[1:k]))
      v = self[s[1:k]].__pyc_fmtarg__(s[k + 1:])
      i += 1
      r = __pyc_c_call__(str, "_CG_fmt_join", str, r, str, v, str, __pyc_c_call__(str, "_CG_fmt_text", str, f, int, i))
      if __pyc_exc__ is not None:
        return r
    return r
  # What a view's repr calls its dict's type: OrderedDict's say "odict".
  def __pyc_view_prefix__(self):
    return "dict"
  def __contains__(self, key):
    if self._mask == 0:
      return False
    h = key.__hash__()
    m = self._mask
    s = (h ^ (h >> 4) ^ (h >> 11)) & m
    p = self._index[s]
    while p:
      if self._keys[p - 1] == key:
        return True
      s = (s + 1) & m
      p = self._index[s]
    return False
  def __eq__(self, d):
    if self._len != len(d):
      return False
    i = 0
    while self._len != 0 and i < self._len:
      k = self._keys[i]
      if not d.__contains__(k):
        return False
      if d[k] != self._vals[i]:
        return False
      i += 1
    return True
  def __ne__(self, d):
    return not self.__eq__(d)
  def __pyc_to_bool__(self):
    return self._len != 0
  # str() of a dict is its repr, through the receiver's class, as CPython's
  # object.__str__: a subclass's __repr__ (Counter's) is what print shows.
  def __str__(self):
    return self.__repr__()
  def __repr__(self):
    x = "{"
    i = 0
    while self._len != 0 and i < self._len:
      if i:
        x += ", "
      x += self._keys[i].__repr__()
      x += ": "
      x += self._vals[i].__repr__()
      i += 1
    x += "}"
    return x

# issue 025 "has no type" bucket: dict(iterable_of_pairs) -- same
# shape as set(iterable) in __pyc__/08_set.py: `dict` has no
# __init__ that accepts a value to build from (only the zero-arg
# form). update()'s existing `other` is itself a dict (`for k in
# other: self[k] = other[k]`), which doesn't fit an iterable of
# (key, value) tuples -- e.g. `dict((x, 0.0) for x in AMINOACIDS)`
# (shedskin's adatron.py). A new function, not a dict method, since
# real Python's dict(iterable) form takes 2-tuples, not another
# dict's `__iter__`-over-keys shape update() already relies on.
#
# issues/178: which form `dict(x)` takes is decided by DISPATCH on x, as
# CPython decides it by whether x has keys(). This used to run the pairs
# loop on everything, so a dict was read as an iterable of pairs and each
# key string split in two (`dict({"ab": 1})` was `{'a': 'b'}`).
def __pyc_dict_from_iterable__(d, x):
  return x.__pyc_dict_into__(d)

# CPython's mapping form: d[k] = m[k] for each k in m.keys().
def __pyc_dict_from_mapping__(d, m):
  for k in m.keys():
    d[k] = m[k]
  return d
