# queue (issues/207): Queue, LifoQueue, PriorityQueue, SimpleQueue.
#
# pyc has no threads, so nothing can fill or empty a queue while a call waits
# on it. A get() or put() that would wait for ever, as CPython's would in a
# program with one thread, raises RuntimeError. With a timeout it waits that
# long and raises Empty or Full, as CPython does.
#
# CPython's constructor makes the store through self._init(maxsize), which a
# subclass may override. Here each class makes its own, so that a queue of
# str and one of int stay apart; a subclass defining _init is refused.
import heapq
import time
from collections import deque

class Empty(Exception):
  pass

class Full(Exception):
  pass

def _wait(timeout, what):
  if timeout is None:
    raise RuntimeError("pyc: " + what + " would wait for ever: there are no other threads")
  if timeout < 0:
    raise ValueError("'timeout' must be a non-negative number")
  time.sleep(timeout)

class Queue:
  def __init__(self, maxsize=0):
    if hasattr(self, "_init"):
      raise NotImplementedError("pyc: a Queue subclass that defines _init is not supported")
    self.maxsize = maxsize
    self.unfinished_tasks = 0
    self.queue = deque()

  def _qsize(self):
    return len(self.queue)

  def _put(self, item):
    self.queue.append(item)

  def _get(self):
    return self.queue.popleft()

  def task_done(self):
    if self.unfinished_tasks <= 0:
      raise ValueError("task_done() called too many times")
    self.unfinished_tasks -= 1

  def join(self):
    if self.unfinished_tasks > 0:
      _wait(None, "Queue.join() with unfinished tasks")

  def qsize(self):
    return self._qsize()

  def empty(self):
    return self._qsize() == 0

  def full(self):
    return 0 < self.maxsize <= self._qsize()

  def put(self, item, block=True, timeout=None):
    if 0 < self.maxsize <= self._qsize():
      if block:
        _wait(timeout, "put() on a full queue")
      raise Full()
    self._put(item)
    self.unfinished_tasks += 1

  def get(self, block=True, timeout=None):
    if self._qsize() == 0:
      if block:
        _wait(timeout, "get() on an empty queue")
      raise Empty()
    return self._get()

  def put_nowait(self, item):
    self.put(item, False)

  def get_nowait(self):
    return self.get(False)

class PriorityQueue(Queue):
  def __init__(self, maxsize=0):
    if hasattr(self, "_init"):
      raise NotImplementedError("pyc: a Queue subclass that defines _init is not supported")
    self.maxsize = maxsize
    self.unfinished_tasks = 0
    self.queue = []

  def _put(self, item):
    heapq.heappush(self.queue, item)

  def _get(self):
    return heapq.heappop(self.queue)

class LifoQueue(Queue):
  def __init__(self, maxsize=0):
    if hasattr(self, "_init"):
      raise NotImplementedError("pyc: a Queue subclass that defines _init is not supported")
    self.maxsize = maxsize
    self.unfinished_tasks = 0
    self.queue = []

  def _put(self, item):
    self.queue.append(item)

  def _get(self):
    return self.queue.pop()

class SimpleQueue:
  def __init__(self):
    self._queue = deque()

  def put(self, item, block=True, timeout=None):
    self._queue.append(item)

  def get(self, block=True, timeout=None):
    if len(self._queue) == 0:
      if block:
        _wait(timeout, "get() on an empty queue")
      raise Empty()
    return self._queue.popleft()

  def put_nowait(self, item):
    self.put(item)

  def get_nowait(self):
    return self.get(False)

  def empty(self):
    return len(self._queue) == 0

  def qsize(self):
    return len(self._queue)
