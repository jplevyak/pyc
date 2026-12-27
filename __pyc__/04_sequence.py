class __list_iter__:
  # list(it) of an iterator: drain what is left, as CPython's list() does.
  def __pyc_tolist__(self):
    r = []
    while self.__pyc_more__():
      r.append(self.__next__())
    return r
  thelist = None
  position = 0
  def __iter__(self):
    # Iterators are self-iterable (Python protocol) -- lets
    # `for x in it:` consume an already-made iterator (functools
    # .reduce, issue 025).
    return self
  def __init__(self, l):
    # __pyc_clone_constants__ on the ctor param puts __list_iter__ on
    # the ifa/issues/045 clone_methods_per_cs track (same lever as
    # range, see __pyc__/05_builtins.py): each creating contour gets
    # its OWN iterator CS (creation_point skips split-parent CS
    # reuse) and __pyc_more__/__next__ split per receiver CS in the
    # PER_CS_RECEIVER stage. Without it, every `for x in lst:` in the
    # program shares iterator CSs whose `thelist` unions ALL iterated
    # lists, so `x` is the union of every loop's element types --
    # which re-fused the per-recursion-level contours the
    # recursive-ES splitting fix separates (ifa/issues/043 shape C;
    # deepcopy over nested lists was the repro).
    self.thelist = __pyc_clone_constants__(l)
  def __pyc_more__(self):
    # ifa/175: `!=` clones constants, so an empty container folds to False
    # here even when `<` shares a contour with non-constant comparisons.
    n = len(self.thelist)
    return n != 0 and self.position < n
  def __next__(self):
    # issues/117: a BARE `it.__next__()` / `next(it)` outside a loop
    # must raise StopIteration past exhaustion, as CPython guarantees --
    # voronoi2's `getnext` is exactly `try: return w.__next__() except
    # StopIteration: return None`. Without the raise the except branch
    # is dead, FA types getnext's result as Site (never None), the
    # `if newsite and ...` guard folds to always-true, and the exhausted
    # call indexes out of range and hands back a null Site.
    #
    # A for-loop never reaches the raise: __pyc_more__ guards it and is
    # called first. Same contract as __pyc_iterator__.__next__ in
    # 00_runtime.py, which already documents it.
    if self.position >= len(self.thelist):
      raise StopIteration()
    self.position += 1
    # issues/218: in range by the test above, but read through the checked
    # __getitem__ all the same. An unchecked read measured no faster
    # (timsort 8.64 s checked, 8.75 s unchecked, 2026-12-04): the check's
    # out-of-range arm leaves for the handler and never rejoins, so clang
    # keeps the in-range path clean.
    return self.thelist.__getitem__(self.position-1)

# issues/218: what a list index out of range does. index_object_checked /
# set_index_object_checked call it, in place of the read or store, when
# the index is outside [-len, len).
def __pyc_list_index_error__():
  raise IndexError("list index out of range")

def __pyc_list_assignment_index_error__():
  raise IndexError("list assignment index out of range")

class list:
  def __pyc_type_name__(self):
    return "list"
  @__pyc_metamethod__
  def __call__(cls, x):  # issues/269: see class str
    return list(x)
  def __pyc_fmt_mapping__(self):  # issues/201
    return True
  def __len__(self):
    return __pyc_primitive__(__pyc_symbol__("len"), self)
  # issues/179, 218: the bounds check is in the primitive, not an `if`
  # here, so __getitem__ stays one primitive the IF1 inliner removes (an
  # `if` made every l[i] a call: timsort +44 %, softrender undispatchable).
  def __getitem__(self, key):
    return __pyc_primitive__(__pyc_symbol__("index_object_checked"), self, key, __pyc_list_index_error__)
  def __pyc_getslice__(self, i, j, s, a, b, c):
    if i is None: i = -2147483648
    if j is None: j = 2147483647
    if s is None: s = 1
    return __pyc_c_call__(__pyc_primitive__(__pyc_symbol__("merge"), self, self),
                          "_CG_list_getslice",
                          list, self,
                          int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), self),
                          int, i,
                          int, j,
                          int, s)
  def __pyc_setslice__(self, i, j, s, a, b, c, v):
    if i is None: i = -2147483648
    if j is None: j = 2147483647
    if s is None: s = 1
    # issues/166: `s` was accepted and then DROPPED -- the C call passed
    # only (i, j, v), so every strided store `a[i:j:k] = v` executed as the
    # contiguous splice `a[i:i+len(v)] = v`, silently truncating the list.
    # That was sieve's `nprimes: 4`. __pyc_getslice__ above has always
    # passed its step; this is the store side catching up.
    return __pyc_c_call__(__pyc_primitive__(__pyc_symbol__("merge_in"), self, v),
                          "_CG_list_setslice",
                          list, self,
                          int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), self),
                          int, i,
                          int, j,
                          int, s,
                          list, v)
  def __setitem__(self, key, value):
    return __pyc_primitive__(__pyc_symbol__("set_index_object_checked"), self,
                             key, value, __pyc_list_assignment_index_error__)
  def __pyc_delslice__(self, i, j, s, a, b, c):
    if i is None: i = -2147483648
    if j is None: j = 2147483647
    if s is None: s = 1
    # ifa/133: deletion cannot ADD an element type, so the constraint
    # must be a SELF-merge (as append uses), not merge_in(self, v).
    # Routing through __pyc_setslice__ asserted that the empty literal's
    # element flows into self -- false on its own terms, and under one
    # CreationSet per sym that literal shares a contour with every user
    # `[]`, so anything a user put in an empty list leaked into every
    # list that had an element deleted.
    # issues/166: the real step `s`, and a dedicated runtime entry point.
    # This used to pin the step to 1 and call _CG_list_setslice with an
    # empty list, because `del o[i:j]` lowered to `o[i:j] = []` and a
    # strided delete arrived indistinguishable from a strided store --
    # passing `s` would have made it an extended-slice store with a length
    # mismatch, i.e. a runtime error, so contiguous deletes were kept
    # working at the cost of `del a[i:j:k]` deleting contiguously.
    # emit_del_target now routes `del` straight here instead, so the step
    # survives, and _CG_list_delslice implements CPython's actual
    # semantics: REMOVE the selected elements and shrink.
    return __pyc_c_call__(__pyc_primitive__(__pyc_symbol__("merge_in"), self, self),
                          "_CG_list_delslice",
                          list, self,
                          int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), self),
                          int, i,
                          int, j,
                          int, s)
  # `del l[i]`: a negative index counts from the end and one out of range
  # raises, as CPython's. This deleted the slice [i:i+1], which is empty
  # for i = -1, so `del l[-1]` silently deleted nothing (issues/205).
  def __delitem__(self, key):
    n = self.__len__()
    if key < 0:
      key += n
    if key < 0 or key >= n:
      raise IndexError("list assignment index out of range")
    return self.__pyc_delslice__(key, key + 1, 1, None, None, None)
  def remove(self, item):
    i = 0
    while i < self.__len__():
      if self[i] == item:
        self.__delitem__(i)
        return None
      i += 1
    # It returned None, silently (issues/207).
    raise ValueError("list.remove(x): x not in list")
  def __iter__(self):
    return __list_iter__(self)
  def __contains__(self, item):
    for x in self:
      if x == item:
        return True
    return False
  def __pyc_tolist__(self):
    # list(xs) copies -- see the list() intercept (issue 025).
    r = []
    for x in self:
      r.append(x)
    return r
  def __pyc_seq_source__(self):
    # issues/110: identity, overriding __pyc_any_type__'s
    # `self.__pyc_tolist__()` -- make_seq copies its source itself, so a
    # list needs no intermediate.
    return self
  def __pyc_tobytearray__(self):
    # bytearray([ints]). CPython requires each in range(0, 256).
    n = len(self)
    r = bytearray(n)
    for i in range(n):
      v = self[i]
      if v < 0 or v > 255:
        raise ValueError("byte must be in range(0, 256)")
      r[i] = v
    return r
  def __pyc_tobytes__(self):
    # bytes(a_list_of_ints) -- CPython requires every element in
    # range(0, 256); out-of-range values are truncated to their low 8
    # bits here rather than raising (pyc has no exception model, issue
    # 011).
    #
    # issues/050: built in CHUNKS, then merged pairwise -- O(n log n)
    # rather than the O(n^2) this used to be. A bare `r = r + chr(v)` per
    # element reallocated and copied the whole prefix every time: 25 s for
    # 400 000 elements against CPython's 0.002 s, with the dead prefixes
    # costing the collector as much again -- see issues/045, where that
    # showed up as tonyjpegdecoder appearing to "hang".
    #
    # Kept in Python rather than moved to a _CG_ helper on purpose. A C
    # helper taking `sizeof_element` was faster still, but removing the
    # chr()/str.__add__ loop shifted FA's trajectory enough that
    # `list.__add__` started being specialised against a `bytes` receiver
    # and rdb.py stopped compiling ("sizeof_element of non-container type
    # 'bytes'", the issues/018 family). This shape keeps that loop.
    parts = []
    chunk = ""
    k = 0
    for v in self:
      chunk = chunk + chr(v)
      k += 1
      if k == 256:
        parts.append(chunk)
        chunk = ""
        k = 0
    if k > 0:
      parts.append(chunk)
    while len(parts) > 1:
      merged = []
      i = 0
      while i + 1 < len(parts):
        merged.append(parts[i] + parts[i + 1])
        i += 2
      if i < len(parts):
        merged.append(parts[i])
      parts = merged
    if len(parts) == 0:
      return "".encode()
    return parts[0].encode()
  def __add__(self, l):
    # list + tuple: build the result with append loops (isinstance
    # branch stays dead in list+list contours, same narrowing
    # pattern as int.__mul__'s reflected dispatch). A tuple is a
    # fixed-arity struct, not list layout, so _CG_list_add can't
    # take it directly. Built INLINE rather than recursing through
    # self.__add__(l.__pyc_tolist__()): the recursive form routed
    # every list+tuple site through shared conversion contours whose
    # merged types cross-contaminated unrelated sites' element types
    # (two different-class list+tuple concats in one program produced
    # union/bottom element types). Arises naturally now that dynamic
    # tuple() returns a list (genetic2's crossover:
    # `args[:k] + (node,) + args[k+1:]`).
    if isinstance(l, tuple):
      r = []
      for k in range(len(self)):
        r.append(self[k])
      for k in range(len(l)):
        r.append(l[k])
      return r
    return __pyc_c_call__(__pyc_primitive__(__pyc_symbol__("merge_in"), self, l),
                          "_CG_list_add",
                          list, self,
                          int, l,
                          int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), self),
                          int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), l))
  def __iadd__(self, l):
    # CPython's list += is extend() then `return self`: it MUTATES, so an
    # alias sees the change (`m = l; l += [2]` leaves m == [1, 2]). This
    # returned self.__add__(l), a new list, so every alias, field or
    # caller's argument silently kept the old contents. extend's per-
    # element append resizes the backing store in place (the list header
    # stays put), and takes any iterable, as CPython's += does.
    self.extend(l)
    return self
  def __mul__(self, n):
    # ifa/154: the argument list is (declared_type, value) PAIRS. A stray
    # unpaired `")"` used to trail this one -- introduced with the body in
    # 04a85584 and referenced by nothing. c_call_codegen steps `i += 2` from
    # rvals[5], so it landed on a TYPE offset and was never emitted, but FA
    # still saw a `str` argument here and it reached the result list's
    # ELEMENT channel. That is where `bh`'s {Body, str} came from.
    return __pyc_c_call__(__pyc_primitive__(__pyc_symbol__("merge"), self, self),
                          "_CG_list_mult",
                          list, self,
                          int, n,
                          int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), self))
  def __rmul__(self, n):
    # `n * self` (n an int): list repetition is commutative, so reuse
    # __mul__ (issue 025 R1 "missing sequence ops").
    return self.__mul__(n)
  def __imul__(self, n):
    # In place, like __iadd__. This was `pass`: `l *= 2` set l to None,
    # with no diagnostic.
    k = len(self)
    if n <= 0:
      self.__pyc_delslice__(0, k, 1, None, None, None)
      return self
    i = 1
    while i < n:
      j = 0
      while j < k:
        self.append(self[j])
        j += 1
      i += 1
    return self
#  @must_specialize("l:list")
  def __eq__(self, l):
    if not isinstance(l, list):
      return False
    ll = len(l)
    lself = len(self)
    if lself != ll:
      return False
    # ifa/160: iterate the OTHER operand's length, not our own. Past the guard
    # above the two are equal, so this is the same loop -- but `ll` is the one
    # that FOLDS when the other operand is an empty literal (`x == []`), and a
    # `range()` over a folded 0 makes the body dead, so `l[i]` is never analysed
    # on a container that has no element to give.
    #
    # With `range(lself)` the bound came from SELF, which does not fold, so the
    # body stayed live and indexed an arity-0 CreationSet: `l[i]` is bottom,
    # `!=` on it cannot resolve, and `x == []` reported four errors -- all of
    # dijkstra2's. Measured: the identical function with the bound switched
    # goes from 5 errors to 0.
    for i in range(ll):
      if l[i] != self[i]:
        return False
    return True
  def __ne__(self, l):
    return not self.__eq__(l)
  # Lexicographic ordering, as CPython defines it for lists: the first
  # unequal element decides, otherwise the shorter list is smaller. list
  # had only __eq__, so `[1, 2] < [1, 3]` did not type -- nor did a
  # max()/min() over (score, list) tuples, which falls through to comparing
  # the lists on a tied score (shedskin_examples/mastermind2, all 44 of its
  # errors). Written out in each method rather than a shared helper taking
  # `l` (RUNTIME.md).
  def __lt__(self, l):
    n = len(self)
    m = len(l)
    i = 0
    while i < n and i < m:
      if self[i] < l[i]:
        return True
      if l[i] < self[i]:
        return False
      i += 1
    return n < m
  def __gt__(self, l):
    n = len(self)
    m = len(l)
    i = 0
    while i < n and i < m:
      if l[i] < self[i]:
        return True
      if self[i] < l[i]:
        return False
      i += 1
    return n > m
  def __le__(self, l):
    return not self.__gt__(l)
  def __ge__(self, l):
    return not self.__lt__(l)
  def append(self, x):
    l = __pyc_primitive__(__pyc_symbol__("len"), self)
    tmp = __pyc_c_call__(__pyc_primitive__(__pyc_symbol__("merge_in"), self, self),
                         "_CG_list_resize",
                         list, self,
                         int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), self),
                         int, l + 1)
    tmp.__setitem__(l, x)
    return tmp
  def extend(self, other):
    # issue 025 R1 "missing sequence ops": extend was an unknown
    # method on list -- silently warned and dropped the call rather
    # than erroring, so `a.extend([2,3])` was a silent no-op
    # (softrender/chull/rdb). append()'s merge_in-tagged resize
    # mutates self's backing store in place (verified: a bare
    # `l.append(x)` inside a helper function already mutates the
    # caller's list with no explicit `l = l.append(x)` rebind
    # needed), so a plain per-element append loop is enough.
    for x in other:
      self.append(x)
    return None
  def insert(self, index, value):
    # issue 025 R1 "missing sequence ops": insert was an unknown
    # method on list (sudoku1's `u.insert(c, (inew, jnew))` /
    # `l.insert(m, backup)`). Grow by one via append (mutates self's
    # backing store in place, see extend's comment above), using
    # `value` itself as the placeholder so the appended slot is
    # already correctly typed, then shift the old tail right by one
    # to open a gap at `i`. Index clamped to CPython's actual
    # `insert` behaviour: negative counts from the end (floored at
    # 0), and past-the-end indices insert at the end.
    n = len(self)
    i = index
    if i < 0:
      i += n
      if i < 0:
        i = 0
    if i > n:
      i = n
    self.append(value)
    j = n
    while j > i:
      self[j] = self[j - 1]
      j -= 1
    self[i] = value
    return None
  def pop(self, index=-1):
    # issue 025 R1 "missing sequence ops": pop(index) was an unknown
    # method on list (sudoku1's `backup = l.pop(m)`; only set.pop()
    # -- no-arg -- existed). Negative index normalized up front so
    # __delitem__ (self.__pyc_setslice__(key, key+1, 1, [])) only
    # ever sees a non-negative key, matching remove()'s own usage.
    n = len(self)
    i = index
    if i < 0:
      i += n
    x = self[i]
    self.__delitem__(i)
    return x
  def index(self, x, start=0, stop=None):
    # CPython's list.index: optional start/stop, normalized like a
    # slice, and ValueError when absent. It used to take no bounds
    # (amaze's `distances2.index(dist, idx+1)` resolved to nothing)
    # and return -1, a choice made before exceptions existed (issue 011).
    n = len(self)
    i = start
    if i < 0:
      i += n
      if i < 0:
        i = 0
    e = n
    if stop is not None:
      e = stop
      if e < 0:
        e += n
      if e > n:
        e = n
    while i < e:
      if self[i] == x:
        return i
      i += 1
    raise ValueError("list.index(x): x not in list")
  def count(self, x):
    n = len(self)
    c = 0
    i = 0
    while i < n:
      if self[i] == x:
        c += 1
      i += 1
    return c
  def reverse(self):
    i = 0
    j = len(self) - 1
    while i < j:
      t = self[i]
      self[i] = self[j]
      self[j] = t
      i += 1
      j -= 1
    return None
  def sort(self, key=None, reverse=False):
    # Stable in-place sort, O(n log^2 n): insertion-sorted blocks merged by
    # SymMerge (Kim & Kutzner; the algorithm of Go's sort.Stable). It was a
    # plain insertion sort, quadratic on the common "sorted prefix +
    # appended batch" shape -- linalg's iterate_sort spent 2.8 s where
    # CPython takes 7 ms. Elements move in place: a buffer list allocated here
    # is one creation point shared by every element type sort is called on.
    # The keys do get a list, `ks`, which every move keeps in step: CPython
    # calls `key` once per element, in order, before it compares anything
    # (issues/271).
    # Stability: an element moves past another only when it compares
    # strictly before it, and reverse=True swaps the operands of `<` rather
    # than reversing afterwards, which is what Python's stability under
    # reverse means. `ks` is None without a key, which keeps each contour
    # monomorphic: a key's type never unions with the element type.
    # Comparisons use ONLY `<`
    # (CPython's contract: voronoi2's Site defines only __lt__/__eq__).
    if key is None:
      self.__pyc_sort__(None, reverse)
    else:
      ks = []
      n = len(self)
      for x in self:
        ks.append(key(x))  # if it raises, the list stays as it was
        # Here, not after the loop: a `key` that always raises leaves `ks`
        # with no element type, and the sort is dead code only from here.
        if len(ks) == n:
          self.__pyc_sort__(ks, reverse)
    return None
  def __pyc_sort__(self, ks, reverse):
    n = len(self)
    bs = 20
    a = 0
    while n != 0 and a < n:  # `!= 0`: ifa/175, dead for a list never written
      b = a + bs
      if b > n:
        b = n
      self.__pyc_isort__(a, b, ks, reverse)
      a = b
    while n != 0 and bs < n:
      a = 0
      while a + bs < n:
        b = a + 2 * bs
        if b > n:
          b = n
        self.__pyc_symmerge__(a, a + bs, b, ks, reverse)
        a = b
      bs = bs * 2
    return None
  def __pyc_before__(self, i, j, ks, reverse):
    # Does element i sort strictly before element j?
    if ks is None:
      if reverse:
        return self[j] < self[i]
      return self[i] < self[j]
    if reverse:
      return ks[j] < ks[i]
    return ks[i] < ks[j]
  def __pyc_swap__(self, i, j, ks):
    t = self[i]
    self[i] = self[j]
    self[j] = t
    if ks is not None:
      k = ks[i]
      ks[i] = ks[j]
      ks[j] = k
    return None
  def __pyc_isort__(self, a, b, ks, reverse):
    i = a + 1
    while i < b:
      j = i
      while j > a and self.__pyc_before__(j, j - 1, ks, reverse):
        self.__pyc_swap__(j, j - 1, ks)
        j = j - 1
      i = i + 1
    return None
  def __pyc_swaprange__(self, a, b, n, ks):
    i = 0
    while i < n:
      self.__pyc_swap__(a + i, b + i, ks)
      i = i + 1
    return None
  def __pyc_rotate__(self, a, m, b, ks):
    # Swap the adjacent blocks [a, m) and [m, b).
    i = m - a
    j = b - m
    while i != j:
      if i > j:
        self.__pyc_swaprange__(m - i, m, j, ks)
        i = i - j
      else:
        self.__pyc_swaprange__(m - i, m + j - i, i, ks)
        j = j - i
    self.__pyc_swaprange__(m - i, m, i, ks)
    return None
  def __pyc_symmerge__(self, a, m, b, ks, reverse):
    # Merge the sorted runs [a, m) and [m, b) in place, stably.
    if m - a == 1:
      i = m
      j = b
      while i < j:
        h = (i + j) // 2
        if self.__pyc_before__(h, a, ks, reverse):
          i = h + 1
        else:
          j = h
      k = a
      while k < i - 1:
        self.__pyc_swap__(k, k + 1, ks)
        k = k + 1
      return None
    if b - m == 1:
      i = a
      j = m
      while i < j:
        h = (i + j) // 2
        if not self.__pyc_before__(m, h, ks, reverse):
          i = h + 1
        else:
          j = h
      k = m
      while k > i:
        self.__pyc_swap__(k, k - 1, ks)
        k = k - 1
      return None
    mid = (a + b) // 2
    n = mid + m
    start = a
    r = m
    if m > mid:
      start = n - b
      r = mid
    p = n - 1
    while start < r:
      c = (start + r) // 2
      if not self.__pyc_before__(p - c, c, ks, reverse):
        start = c + 1
      else:
        r = c
    end = n - start
    if start < m and m < end:
      self.__pyc_rotate__(start, m, end, ks)
    if a < start and start < mid:
      self.__pyc_symmerge__(a, start, mid, ks, reverse)
    if mid < end and end < b:
      self.__pyc_symmerge__(mid, end, b, ks, reverse)
    return None
  def __str__(self):
    x = "["
    for k in range(0,len(self)):
      if (k):
        x += ", "
      x += self[k].__repr__()
    x += "]"
    return x
  def __hash__(self):
    # Real Python lists aren't hashable (mutability), but pyc's own
    # `tuple(iterable)` intercept (issue 025: dynamic-length tuple()
    # can't be a true fixed-arity tuple struct, see tuple's
    # __pyc_tolist__ comment above) returns a LIST standing in for
    # what the caller thinks is an immutable tuple -- so
    # `hash(tuple(a_list))` (sudoku1/sudoku2's
    # `hash(tuple(puzzle[c]))` board-row memo key) needs list to be
    # hashable too, or the compromise leaks. Same algorithm as
    # tuple.__hash__ above (see its comment for why an index loop and
    # an inexact-vs-CPython value are both fine here).
    h = 0
    n = len(self)
    for k in range(n):
      h = __pyc_c_call__(int, "_CG_hash_mix", int, h, int, self[k].__hash__())  # wraps; see pyc_c_runtime.h
    return h
  # ifa/issues/086: l.copy(), the same shallow copy as copy.copy(l).
  # issues/182: the value `f(*self)` gives the callee's `*args`.
  def __pyc_star_args__(self):
    return tuple(self)
  def copy(self):
    return self.__pyc_copy__()
  def __pyc_copy__(self):
    # ifa/issues/118: SHALLOW copy -- a new list, the same element
    # references. The copy primitive cannot do this: cg.cc emits
    # identity for a non-Type_RECORD destination and a generic list is
    # Type_PRIMITIVE, so it aliased. Index loop per house style.
    r = []
    for k in range(len(self)):
      r.append(self[k])
    return r
  def __pyc_deepcopy__(self):
    # issues/029: element-recursive list copy. Elements dispatch
    # their own __pyc_deepcopy__ (records: synthesized per-class;
    # scalars/strings: the any-type shallow fallback; None:
    # identity). Index loop per house style.
    r = []
    for k in range(len(self)):
      r.append(self[k].__pyc_deepcopy__())
    return r
  def __pyc_to_bool__(self):
    return self.__len__() != 0

class __tuple_iter__:
  # list(it) of an iterator: drain what is left, as CPython's list() does.
  def __pyc_tolist__(self):
    r = []
    while self.__pyc_more__():
      r.append(self.__next__())
    return r
  thetuple = None
  position = 0
  def __iter__(self):
    # Iterators are self-iterable (Python protocol) -- lets
    # `for x in it:` consume an already-made iterator (functools
    # .reduce, issue 025).
    return self
  def __init__(self, t):
    self.thetuple = t
  def __pyc_more__(self):
    # ifa/175: `!=` clones constants, so an empty container folds to False
    # here even when `<` shares a contour with non-constant comparisons.
    n = len(self.thetuple)
    return n != 0 and self.position < n
  def __next__(self):
    self.position += 1
    return self.thetuple.__getitem__(self.position-1)

class tuple:
  def __pyc_type_name__(self):
    return "tuple"
  @__pyc_metamethod__
  def __call__(cls, x):  # issues/269: see class str
    return tuple(x)
  # issues/174: a tuple right operand of `%` is the argument list itself,
  # whatever its layout (a runtime-length tuple from tuple(list) or a slice
  # is list layout and was passed to the format as ONE pointer). CPython's
  # two count errors, in its words.
  def __pyc_star_args__(self):
    return self
  def __pyc_fmtargs__(self, n):
    if len(self) < n:
      raise TypeError("not enough arguments for format string")
    if len(self) > n:
      raise TypeError("not all arguments converted during string formatting")
    return self
  # __repr__ and __hash__ are NOT here: both dispatch a method on an
  # ELEMENT, so a loop index (whose type is the union of every field)
  # leaves the dispatch unresolvable for a heterogeneous tuple
  # (issues/119). They are generated UNROLLED at the program's max
  # arity by inject_tuple_methods (python_ifa_main.cc), like
  # __eq__/__lt__ before them. __str__ is CPython's object.__str__, so a
  # subclass's own __repr__ is what str() and print show (issues/220).
  def __str__(self):
    return self.__repr__()
  def __pyc_getslice__(self, i, j, s, a, b, c):
    if i is None: i = -2147483648
    if j is None: j = 2147483647
    if s is None: s = 1
    # ifa/issues/109: a tuple slice has a RUNTIME arity, which a
    # fixed-arity record cannot express -- but a tuple does not have to
    # stay a record. `sizeof_element` here reads the generic element,
    # which populating (exactly what a non-constant access does) makes
    # tuple_able() false, so clone.cc gives this CreationSet LIST layout
    # -- the same "unknown arity, known element type" representation a
    # list already has. Requires PYC_TUPELEM for sym_tuple to HAVE an
    # element sym at all (ifa/issues/104).
    # ifa/102: _CG_tuple_getslice marks the result as a dynamic tuple in
    # its header, so a {list, tuple} receiver can be dispatched on it.
    return __pyc_c_call__(__pyc_primitive__(__pyc_symbol__("merge"), self, self),
                          "_CG_tuple_getslice",
                          list, self,
                          int, __pyc_primitive__(__pyc_symbol__("sizeof_element"), self),
                          int, i,
                          int, j,
                          int, s)
  def __getitem__(self, key):
    # issues/179: out of range raises, as CPython's.
    n = __pyc_primitive__(__pyc_symbol__("len"), self)
    if key >= n or key < -n:
      raise IndexError("tuple index out of range")
    return __pyc_primitive__(__pyc_symbol__("index_object"), self, __pyc_clone_constants__(key))
  # issues/175 step 3: a tuple is immutable. This stored, silently.
  def __setitem__(self, key, value):
    raise TypeError("'tuple' object does not support item assignment")
  def __iter__(self):
    return __tuple_iter__(self)
  def __len__(self):
    return __pyc_primitive__(__pyc_symbol__("len"), self)
  # __contains__, count and index are generated UNROLLED too
  # (inject_tuple_methods): each compares an element by `==`, and a loop
  # index cannot read a heterogeneous record tuple.
  def __pyc_to_bool__(self):
    return self.__len__() != 0
  def __pyc_tolist__(self):
    # list(t) and dynamic tuple(xs) both land here via the
    # list()/tuple() intercepts (python_ifa_build_if1.cc, issue
    # 025). Dynamic-length tuple() returns a LIST: pyc tuples are
    # fixed-arity structs, so tuple(iterable) can't be a true tuple
    # -- same documented compromise as zip/map/filter/enumerate/
    # reversed returning lists (indexing/iteration/len behave
    # identically; printing/hashing differ).
    #
    # INDEX loop, not `for x in self`: a program that iterates two
    # DIFFERENT-arity tuples shares one __tuple_iter__ CS whose
    # folded per-arity len and prototype method-pointer slots cross
    # wires (segfault -- pre-existing at user level too, see
    # ifa/issues/047). Indexing (like tuple.__str__'s loop) never
    # touches the iterator.
    r = []
    for k in range(len(self)):
      r.append(self[k])
    return r
  def __pyc_tuplify__(self):
    return self
  # CPython's fallback for a type with no in-place method: `x op= y` is
  # `x = x op y`. Issue 034 synthesizes it for record classes only, so a
  # builtin value type spells it out (rdb's `basis &= MatchRule(...)`).
  def __iadd__(self, x):
    return self.__add__(x)
  def __add__(self, t):
    # Dynamic tuple concatenation returns a LIST -- fixed-arity
    # structs can't concatenate at runtime; the compile-time
    # literal fold (try_fold_tuple_arity, issues/025 R1 item 4)
    # handles `(a, b) + (c,)` shapes, this covers NAMED tuple
    # values (chess's `queenLines = bishopLines + rookLines`).
    # Same list-for-dynamic-tuple compromise as tuple()/zip/map.
    # Inline index loops, not shared conversion helpers (see
    # list.__add__'s cross-contamination note).
    r = []
    for k in range(len(self)):
      r.append(self[k])
    for k in range(len(t)):
      r.append(t[k])
    # ifa/issues/090: hand the result back as a TUPLE, not a list. The
    # list was the old compromise -- a fixed-arity struct cannot
    # concatenate at runtime -- but make_seq gives a tuple whose arity
    # IS a runtime value (issues/110). Returning a list made
    # `t = t + (i, i+1)` a {tuple, list} union, which is what actually
    # blocked that loop, not the differing arities.
    return __pyc_primitive__(__pyc_symbol__("make_seq"), tuple, r)
  # __eq__/__lt__ are primitives (issue 025, tictactoe): a Python
  # element loop indexes self[i]/t[i] with a VARIABLE i, which collapses
  # a heterogeneous fixed-arity tuple to the union of ALL its element
  # types -- so `a < b` compares e.g. int against tuple and fails FA.
  # The primitive's codegen (cg.cc/cg_emit_llvm.cc) instead compares
  # field-by-field using each operand's CONCRETE field types, recursing
  # for nested tuples and handling differing arity per Python semantics
  # (== across arity is False; < uses the common-prefix / shorter-is-less
  # rule).
  # issue 069 (per-program unroll): tuple __eq__ and __lt__ are GENERATED
  # at ast_to_if1 time with the program's max tuple arity and injected onto
  # this class (see inject_tuple_compare in python_ifa_main.cc), so the
  # constant-index unroll count fits the program exactly instead of a fixed
  # bound. They are constant-index / len-guarded folds where each element
  # step is an ordinary send (issue 067 layer 3 fix). __ne__/__le__/__gt__/
  # __ge__ below delegate to the injected __eq__/__lt__.
  def __ne__(self, t):
    return not self.__eq__(t)
  def __le__(self, t):
    return not t.__lt__(self)
  def __gt__(self, t):
    return t.__lt__(self)
  def __ge__(self, t):
    return not self.__lt__(t)