# issues/196: collections.abc names in annotations, as shedskin uses them.
from collections.abc import Iterable, Iterator
from collections import defaultdict, deque


def total(xs: Iterable[int]) -> int:
    t = 0
    for x in xs:
        t += x
    return t


def evens(n: int) -> Iterator[int]:
    for i in range(n):
        if i % 2 == 0:
            yield i


d = defaultdict(int)
d["a"] += 2
q = deque([1, 2])
q.append(3)
print(total([1, 2, 3]), list(evens(7)), d["a"], q.popleft())
