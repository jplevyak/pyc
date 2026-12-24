# issues/241: the fields are CPython's, and a bound that was not given is None.
class slice:
  start = None
  stop = None
  step = None
  def __init__(self, astop):
    self.stop = astop
  def __init__(self, astart, astop, astep=None):
    self.start = astart
    self.stop = astop
    self.step = astep
  def __repr__(self):
    return "slice(" + repr(self.start) + ", " + repr(self.stop) + ", " + repr(self.step) + ")"
  def __str__(self):
    return self.__repr__()
  def __eq__(self, x):
    if not isinstance(x, slice):
      return False
    return self.start == x.start and self.stop == x.stop and self.step == x.step
  def __ne__(self, x):
    return not self.__eq__(x)
  def __hash__(self):
    # Hashable since CPython 3.12, as the tuple of the three.
    return hash((self.start, self.stop, self.step))
  # The bounds as the built-in sequences' C helpers take them.
  def __pyc_lo__(self):
    x = self.start
    if x is None:
      return -2147483648
    return x
  def __pyc_hi__(self):
    x = self.stop
    if x is None:
      return 2147483647
    return x
  def __pyc_by__(self):
    x = self.step
    if x is None:
      return 1
    return x
  def __pyc_get__(self, seq):
    return seq.__pyc_getslice__(self.__pyc_lo__(), self.__pyc_hi__(), self.__pyc_by__(), None, None, None)
  def __pyc_set__(self, seq, v):
    return seq.__pyc_setslice__(self.__pyc_lo__(), self.__pyc_hi__(), self.__pyc_by__(), None, None, None, v)
  def __pyc_del__(self, seq):
    return seq.__pyc_delslice__(self.__pyc_lo__(), self.__pyc_hi__(), self.__pyc_by__(), None, None, None)
  def indices(self, n):
    if n < 0:
      raise ValueError("length should not be negative")
    s = self.__pyc_by__()
    if s == 0:
      raise ValueError("slice step cannot be zero")
    low = -1 if s < 0 else 0
    high = n - 1 if s < 0 else n
    start = self.start
    if start is None:
      i = high if s < 0 else low
    elif start < 0:
      i = max(start + n, low)
    else:
      i = min(start, high)
    stop = self.stop
    if stop is None:
      j = low if s < 0 else high
    elif stop < 0:
      j = max(stop + n, low)
    else:
      j = min(stop, high)
    return (i, j, s)
