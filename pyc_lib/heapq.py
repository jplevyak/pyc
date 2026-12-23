# pyc shim for the standard `heapq` module (binary min-heap on a plain
# list). Algorithm mirrors CPython's heapq.py (siftdown/siftup),
# including its `heap.pop()` for the shrink.
#
# It used to shrink with `heap[n-1:n] = []`, because `list.pop()` did not
# exist when this shim was written; issues/025 R1 added it and the note
# went stale. That workaround was not merely redundant -- it was a
# CORRECTNESS bug under ifa/128's start-merged posture (PYC_CSDCPA1).
# `__pyc_setslice__` opens with `merge_in(self, v)`, which asserts that
# v's elements flow into self; with one CreationSet per sym the `[]`
# literal here shares a contour with every other empty list in the
# program, so any element any caller put in one leaked into every heap
# that had an element popped. On tests/test_heapq.py that put `tuple`
# into the element of `data = [9, 4, 7, ...]`, and codegen then emitted
# `((_CG_void*)(_CG_list_ptr(t10)))[6] = 8` -- an int stored through a
# pointer-typed element. See ifa/issues/133, which fixed the same shape
# in `__pyc__/04_sequence.py`'s `__delitem__` and predicted this one:
# a hand-written slice assignment keeps the merge, because there the
# `merge_in` is real.

def _siftdown(heap, startpos, pos):
    newitem = heap[pos]
    while pos > startpos:
        parentpos = (pos - 1) >> 1
        parent = heap[parentpos]
        if newitem < parent:
            heap[pos] = parent
            pos = parentpos
            continue
        break
    heap[pos] = newitem

def _siftup(heap, pos):
    endpos = len(heap)
    startpos = pos
    newitem = heap[pos]
    childpos = 2 * pos + 1
    while childpos < endpos:
        rightpos = childpos + 1
        if rightpos < endpos and not heap[childpos] < heap[rightpos]:
            childpos = rightpos
        heap[pos] = heap[childpos]
        pos = childpos
        childpos = 2 * pos + 1
    heap[pos] = newitem
    _siftdown(heap, startpos, pos)

def heappush(heap, item):
    heap.append(item)
    _siftdown(heap, 0, len(heap) - 1)

def heappop(heap):
    lastelt = heap.pop()
    if heap:
        returnitem = heap[0]
        heap[0] = lastelt
        _siftup(heap, 0)
        return returnitem
    return lastelt

def heapreplace(heap, item):
    returnitem = heap[0]
    heap[0] = item
    _siftup(heap, 0)
    return returnitem

def heappushpop(heap, item):
    if heap and heap[0] < item:
        tmp = heap[0]
        heap[0] = item
        item = tmp
        _siftup(heap, 0)
    return item

def heapify(heap):
    n = len(heap)
    i = n // 2 - 1
    while i >= 0:
        _siftup(heap, i)
        i -= 1


# nlargest and nsmallest are defined by CPython's documentation as the slice
# of a sort, ties in input order; its heap only saves comparisons.
def nlargest(n, iterable, key=None):
    out = sorted(iterable, key=key, reverse=True)
    return out[:n] if n > 0 else out[:0]


def nsmallest(n, iterable, key=None):
    out = sorted(iterable, key=key)
    return out[:n] if n > 0 else out[:0]


# The heads of merge()'s inputs, a heap of stream numbers. The numbers are
# ordered by each stream's current key, then by position, so merging is
# stable, in reverse too.
class _MergeState:
    def __init__(self, reverse):
        self.reverse = reverse
        self.its = []
        self.vals = []
        self.keys = []
        self.heap = []

    def before(self, i, j):
        a = self.keys[i]
        b = self.keys[j]
        if self.reverse:
            if b < a:
                return True
            if a < b:
                return False
        else:
            if a < b:
                return True
            if b < a:
                return False
        return i < j

    def sift(self, pos):
        h = self.heap
        n = len(h)
        item = h[pos]
        while True:
            c = 2 * pos + 1
            if c >= n:
                break
            if c + 1 < n and self.before(h[c + 1], h[c]):
                c += 1
            if not self.before(h[c], item):
                break
            h[pos] = h[c]
            pos = c
        h[pos] = item

    def heapify(self):
        for i in range(len(self.heap) // 2 - 1, -1, -1):
            self.sift(i)


def merge(*iterables, key=None, reverse=False):
    st = _MergeState(reverse)
    for x in iterables:
        it = iter(x)
        for v in it:
            st.heap.append(len(st.its))
            st.its.append(it)
            st.vals.append(v)
            st.keys.append(v if key is None else key(v))
            break
    st.heapify()
    while st.heap:
        i = st.heap[0]
        yield st.vals[i]
        more = False
        for v in st.its[i]:
            st.vals[i] = v
            # With one input left there is nothing to compare: CPython stops
            # calling key.
            if len(st.heap) > 1:
                st.keys[i] = v if key is None else key(v)
            more = True
            break
        if not more:
            last = st.heap.pop()
            if st.heap:
                st.heap[0] = last
        if st.heap:
            st.sift(0)
