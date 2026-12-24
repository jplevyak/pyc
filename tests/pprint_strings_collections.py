# pprint of strings, bytes and the collections types (issues/207).
from pprint import pprint
s = "The quick brown fox jumped over the lazy dog, and then it jumped again.\nTwo lines\nof text " + "word " * 20
pprint(s)
pprint(s, width=30)
pprint([s, "short"], width=40)
pprint({"k": s}, width=40)
pprint(b"some bytes that are long enough to be wrapped", width=20)
pprint([b"some bytes that are long enough to be wrapped"], width=20)
pprint(bytearray(b"some bytes that are long enough to be wrapped"), width=40)
pprint("\u00e9\u00e8 \u4e2d\u6587 " * 9, width=30)
pprint("x" * 100, width=30)
pprint("")
from collections import OrderedDict, Counter, deque, ChainMap
pprint(OrderedDict([("one", 1), ("two", 2), ("three", 3)]), width=20)
pprint(OrderedDict([("one", 1)]))
pprint(Counter("abracadabra"), width=20)
pprint(deque([10, 20, 30, 40]), width=15)
pprint(deque([10, 20, 30, 40], maxlen=6), width=15)
pprint(ChainMap({"a": 1, "b": 2}, {"c": 3}), width=15)
pprint({30, 10, 20}, width=8)
pprint(frozenset([30, 10, 20]), width=8)
