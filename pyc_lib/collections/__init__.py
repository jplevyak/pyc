def namedtuple(typename, field_names, rename=False, defaults=None, module=None):
    # Bound so that it can be imported. The frontend lowers a module-level
    # `X = namedtuple("X", fields)`, and a class whose only base is such a
    # call, to a subclass of tuple (python_ifa_dataclass.cc, issues/220), and
    # refuses every other use, so this body is never compiled.
    pass


class deque:
    # A list plus a head index: popleft advances `head` and the consumed
    # prefix is dropped once it is more than half the list, so both ends
    # are amortized O(1), as CPython's deque is. popleft used to be
    # `self.d.pop(0)`, O(n): sokoban's breadth-first search pops 170k states
    # off a queue of up to 19k, and one solve took 27 s against 0.8 s.
    #
    # maxlen is CPython's attribute, None or an int, as given; the logic
    # reads _maxlen, an int with -1 for none (issues/207).
    def __init__(self, iterable=None, maxlen=None):
        self.head = 0
        self.maxlen = maxlen
        self._maxlen = -1 if maxlen is None else maxlen
        if maxlen is not None and maxlen < 0:
            raise ValueError("maxlen must be non-negative")
        self.d = []
        if iterable:
            for x in iterable:
                self.append(x)

    def append(self, item):
        if self._maxlen == 0:
            return
        if self._maxlen > 0 and len(self) >= self._maxlen:
            self.head += 1
        self.d.append(item)

    def appendleft(self, item):
        if self._maxlen == 0:
            return
        if self._maxlen > 0 and len(self) >= self._maxlen:
            self.d.pop()
        if self.head > 0:
            self.head -= 1
            self.d[self.head] = item
        else:
            self.d.insert(0, item)

    def extend(self, iterable):
        for x in iterable:
            self.append(x)

    def extendleft(self, iterable):
        for x in iterable:
            self.appendleft(x)

    def _items(self):
        return self.d[self.head:]

    def _reset(self, items):
        self.d = items
        self.head = 0

    def rotate(self, n=1):
        k = len(self)
        if k == 0:
            return
        n = n % k
        if n:
            items = self._items()
            self._reset(items[k - n:] + items[:k - n])

    def insert(self, i, x):
        if self._maxlen >= 0 and len(self) >= self._maxlen:
            raise IndexError("deque already at its maximum size")
        items = self._items()
        items.insert(i, x)
        self._reset(items)

    def remove(self, value):
        items = self._items()
        for k in range(len(items)):
            if items[k] == value:
                del items[k]
                self._reset(items)
                return
        raise ValueError(repr(value) + " is not in deque")

    def count(self, value):
        n = 0
        for x in self._items():
            if x == value:
                n += 1
        return n

    def index(self, value):
        items = self._items()
        for k in range(len(items)):
            if items[k] == value:
                return k
        raise ValueError(repr(value) + " is not in deque")

    def reverse(self):
        items = self._items()
        items.reverse()
        self._reset(items)

    def copy(self):
        c = deque(None, self.maxlen)
        c.d = self._items()
        return c

    def __copy__(self):
        return self.copy()

    def __contains__(self, value):
        for x in self._items():
            if x == value:
                return True
        return False

    def __setitem__(self, i, value):
        n = len(self)
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise IndexError("deque index out of range")
        self.d[self.head + i] = value

    def __delitem__(self, i):
        items = self._items()
        n = len(items)
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise IndexError("deque index out of range")
        del items[i]
        self._reset(items)

    def __reversed__(self):
        items = self._items()
        items.reverse()
        return iter(items)

    def __eq__(self, other):
        return self._items() == other._items()

    def __ne__(self, other):
        return not self.__eq__(other)

    def __iadd__(self, other):
        self.extend(other)
        return self

    def __repr__(self):
        if self._maxlen < 0:
            return "deque(" + repr(self._items()) + ")"
        return "deque(" + repr(self._items()) + ", maxlen=" + str(self._maxlen) + ")"

    def popleft(self):
        if self.head >= len(self.d):
            raise IndexError("pop from an empty deque")
        x = self.d[self.head]
        self.head += 1
        if self.head >= 64 and self.head * 2 >= len(self.d):
            self.d = self.d[self.head:]
            self.head = 0
        return x

    def pop(self):
        if self.head >= len(self.d):
            raise IndexError("pop from an empty deque")
        return self.d.pop()

    def clear(self):
        self.d = []
        self.head = 0

    def __getitem__(self, i):
        n = len(self.d) - self.head
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise IndexError("deque index out of range")
        return self.d[self.head + i]

    def __len__(self):
        return len(self.d) - self.head

    def __iter__(self):
        return iter(self.d[self.head:])

    def __pyc_tobytes__(self):
        # bytes(a_deque_of_ints) (rsync's `bytes(window)`): CPython builds
        # bytes from any iterable of ints; the list path does the checking.
        return self.d[self.head:].__pyc_tobytes__()

# defaultdict, as CPython's: a subclass of dict whose __missing__ inserts
# default_factory() (issues/207). isinstance(d, dict) is True, and == is
# dict's, so it equals a plain dict with the same items (life's
# `board in history`).
class defaultdict(dict):
    def __init__(self, factory=None, initial=None):
        super().__init__()
        self.default_factory = factory
        if initial:
            for k in initial:
                self[k] = initial[k]

    # No factory: a missing key is a KeyError, as for a plain dict (it once
    # inserted None, silently).
    def __missing__(self, key):
        if self.default_factory is None:
            raise __pyc_key_error__(repr(key))  # as dict does: str(KeyError(k)) is repr(k)
        v = self.default_factory()
        self[key] = v
        return v

    def copy(self):
        c = defaultdict(self.default_factory)
        for k in self:
            c[k] = self[k]
        return c

    # CPython prints the factory's repr, `defaultdict(<class 'list'>, {...})`,
    # which pyc cannot produce for a class or function value; refused rather
    # than printed some other way (issues/207).
    def __repr__(self):
        raise NotImplementedError("pyc: repr() of a defaultdict needs its factory's repr (issues/207); print dict(d)")


# Counter, as CPython's: a dict of counts whose missing keys count 0
# (issues/207). A subclass of dict, so isinstance(c, dict) is True and
# every dict method is dict's; a missing key reads 0 through __missing__.
class Counter(dict):
    def __init__(self, iterable=None, **kwds):
        super().__init__()
        if iterable is not None:
            self.update(iterable)
        if kwds:
            self.update(kwds)

    def __missing__(self, key):
        return 0

    def update(self, iterable):
        if isinstance(iterable, dict):
            for k in iterable:
                self[k] = self[k] + iterable[k]
        else:
            for k in iterable:
                self[k] = self[k] + 1

    def subtract(self, iterable):
        if isinstance(iterable, dict):
            for k in iterable:
                self[k] = self[k] - iterable[k]
        else:
            for k in iterable:
                self[k] = self[k] - 1

    # A missing key is ignored, as CPython's.
    def __delitem__(self, key):
        if key in self:
            super().__delitem__(key)

    def copy(self):
        return Counter(self)

    def total(self):
        t = 0
        for k in self:
            t += self[k]
        return t

    # Highest count first; equal counts in insertion order (CPython's
    # sorted(..., reverse=True) and nlargest are both stable).
    def most_common(self, n=None):
        items = [(k, self[k]) for k in self]
        items.sort(key=_count_of, reverse=True)
        if n is None:
            return items
        if n < 0:
            n = 0
        return items[:n]

    def elements(self):
        out = []
        for k in self:
            for i in range(self[k]):
                out.append(k)
        return iter(out)

    # Equal when every count is equal, a missing key counting as zero
    # (CPython 3.10+).
    def __eq__(self, other):
        for k in self:
            if self[k] != other[k]:
                return False
        for k in other:
            if self[k] != other[k]:
                return False
        return True

    def __ne__(self, other):
        return not self.__eq__(other)

    def _keep_positive(self):
        out = Counter()
        for k in self:
            if self[k] > 0:
                out[k] = self[k]
        return out

    def __add__(self, other):
        out = Counter()
        for k in self:
            v = self[k] + other[k]
            if v > 0:
                out[k] = v
        for k in other:
            if k not in self and other[k] > 0:
                out[k] = other[k]
        return out

    def __sub__(self, other):
        out = Counter()
        for k in self:
            v = self[k] - other[k]
            if v > 0:
                out[k] = v
        for k in other:
            if k not in self and other[k] < 0:
                out[k] = 0 - other[k]
        return out

    def __or__(self, other):
        out = Counter()
        for k in self:
            v = self[k]
            o = other[k]
            m = o if v < o else v
            if m > 0:
                out[k] = m
        for k in other:
            if k not in self and other[k] > 0:
                out[k] = other[k]
        return out

    def __and__(self, other):
        out = Counter()
        for k in self:
            v = self[k]
            o = other[k]
            m = v if v < o else o
            if m > 0:
                out[k] = m
        return out

    def __pos__(self):
        return self._keep_positive()

    def __neg__(self):
        out = Counter()
        for k in self:
            if self[k] < 0:
                out[k] = 0 - self[k]
        return out

    # In place, as CPython's: an alias sees the change.
    def _replace(self, other):
        self.clear()
        for k in other:
            self[k] = other[k]
        return self

    def __iadd__(self, other):
        return self._replace(self + other)

    def __isub__(self, other):
        return self._replace(self - other)

    def __ior__(self, other):
        return self._replace(self | other)

    def __iand__(self, other):
        return self._replace(self & other)

    def __repr__(self):
        if not self:
            return "Counter()"
        parts = []
        for kv in self.most_common():
            parts.append(repr(kv[0]) + ": " + repr(kv[1]))
        return "Counter({" + ", ".join(parts) + "})"


def _count_of(kv):
    return kv[1]


# OrderedDict, as CPython's: a dict that remembers insertion order (which
# pyc's dict does too) plus move_to_end, popitem(last=) and an order-aware
# == between two OrderedDicts (issues/207). A subclass of dict, so
# isinstance(od, dict) is True and every other method is dict's.
class OrderedDict(dict):
    def __init__(self, items=None):
        super().__init__()
        if items is not None:
            self.update(items)

    def update(self, items):
        if isinstance(items, dict):
            for k in items:
                self[k] = items[k]
        else:
            for kv in items:
                self[kv[0]] = kv[1]

    def __reversed__(self):
        ks = list(self)
        ks.reverse()
        return iter(ks)

    def copy(self):
        return OrderedDict(self)

    def __pyc_view_prefix__(self):
        return "odict"

    def popitem(self, last=True):
        if not self:
            raise KeyError("dictionary is empty")
        ks = list(self)
        k = ks[-1] if last else ks[0]
        v = self[k]
        del self[k]
        return (k, v)

    def move_to_end(self, key, last=True):
        v = self[key]
        if last:
            del self[key]
            self[key] = v
        else:
            ks = list(self)
            vs = [self[k] for k in ks]
            self.clear()
            self[key] = v
            for i in range(len(ks)):
                if not (ks[i] == key):
                    self[ks[i]] = vs[i]

    # Order matters between two OrderedDicts; against a plain dict it does
    # not, as in CPython.
    def __eq__(self, other):
        if isinstance(other, OrderedDict):
            return list(self.items()) == list(other.items())
        return super().__eq__(other)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __repr__(self):
        if not self:
            return "OrderedDict()"
        return "OrderedDict(" + super().__repr__() + ")"


# ChainMap, as CPython's: a list of mappings searched in order; writes go to
# the first. keys(), values() and items() are live views, as the mixins of
# collections.abc.MutableMapping return.
class _ChainKeys:
    def __init__(self, m):
        self._mapping = m

    def __len__(self):
        return len(self._mapping)

    def __iter__(self):
        return iter(self._mapping)

    def __contains__(self, key):
        return key in self._mapping

    def __repr__(self):
        return "KeysView(" + repr(self._mapping) + ")"


class _ChainValues:
    def __init__(self, m):
        self._mapping = m

    def __len__(self):
        return len(self._mapping)

    def __iter__(self):
        for k in self._mapping:
            yield self._mapping[k]

    def __repr__(self):
        return "ValuesView(" + repr(self._mapping) + ")"


class _ChainItems:
    def __init__(self, m):
        self._mapping = m

    def __len__(self):
        return len(self._mapping)

    def __iter__(self):
        for k in self._mapping:
            yield (k, self._mapping[k])

    def __repr__(self):
        return "ItemsView(" + repr(self._mapping) + ")"


class ChainMap:
    def __init__(self, *maps):
        self.maps = list(maps) or [{}]

    def __missing__(self, key):
        raise __pyc_key_error__(repr(key))  # as dict does: str(KeyError(k)) is repr(k)

    def __getitem__(self, key):
        for m in self.maps:
            try:
                return m[key]  # not `key in m`: a defaultdict supplies one
            except KeyError:
                pass
        return self.__missing__(key)

    def get(self, key, default=None):
        return self[key] if key in self else default

    # The key order is CPython's: the last mapping's keys come first.
    def _key_dict(self):
        d = {}
        for m in reversed(self.maps):
            for k in m:
                d[k] = True
        return d

    def __len__(self):
        return len(self._key_dict())

    def __iter__(self):
        return iter(self._key_dict())

    def __contains__(self, key):
        for m in self.maps:
            if key in m:
                return True
        return False

    def __bool__(self):
        for m in self.maps:
            if m:
                return True
        return False

    def __repr__(self):
        return "ChainMap(" + ", ".join([repr(m) for m in self.maps]) + ")"

    def keys(self):
        return _ChainKeys(self)

    def values(self):
        return _ChainValues(self)

    def items(self):
        return _ChainItems(self)

    def copy(self):
        return _chain([self.maps[0].copy()] + self.maps[1:])

    def __copy__(self):
        return self.copy()

    def new_child(self, m=None, **kwargs):
        first = {} if m is None else m
        for k in kwargs:
            first[k] = kwargs[k]
        return _chain([first] + self.maps)

    @property
    def parents(self):
        return _chain(self.maps[1:])

    def __setitem__(self, key, value):
        self.maps[0][key] = value

    def __delitem__(self, key):
        if key not in self.maps[0]:
            raise __pyc_key_error__(repr("Key not found in the first mapping: " + repr(key)))
        del self.maps[0][key]

    def setdefault(self, key, default=None):
        if key in self:
            return self[key]
        self[key] = default
        return default

    def update(self, other):
        for k in other:
            self.maps[0][k] = other[k]

    def popitem(self):
        if not self.maps[0]:
            raise __pyc_key_error__(repr("No keys found in the first mapping."))
        return self.maps[0].popitem()

    def pop(self, key, *args):
        if key not in self.maps[0] and len(args) == 0:
            raise __pyc_key_error__(repr("Key not found in the first mapping: " + repr(key)))
        return self.maps[0].pop(key, *args)

    def clear(self):
        self.maps[0].clear()

    def __eq__(self, other):
        if len(self) != len(other):
            return False
        for k in self:
            if k not in other or not (self[k] == other[k]):
                return False
        return True

    def __ne__(self, other):
        return not self.__eq__(other)

    def __ior__(self, other):
        self.update(other)
        return self

    def __or__(self, other):
        c = self.copy()
        c.update(other)
        return c


# A ChainMap over an existing list of maps.
def _chain(maps):
    c = ChainMap()
    if maps:
        c.maps = maps
    return c
