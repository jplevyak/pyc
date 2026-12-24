# pprint (issues/207): every width, indent, depth and compact setting over nested
# lists, dicts and a mixed tuple.
from pprint import pformat, isreadable, saferepr
def t(o):
    for indent in range(0, 4, 2):
        for width in [1, 8, 13, 20, 27, 40, 80]:
            for compact in (False, True):
                print(indent, width, compact)
                print(pformat(o, indent=indent, width=width, compact=compact))
    for depth in range(1, 5):
        for width in (4, 30):
            print(depth, width)
            print(pformat(o, depth=depth, width=width, sort_dicts=False, underscore_numbers=True))
    print(saferepr(o), isreadable(o))
t({"beta": [1, 22, 333333], "alpha": [], "gamma gamma": list(range(12))})
t({3: {"x": 1.5}, 1: {}, 2: {"yy": 2.25, "a": -1e100}})
t((1, "two words here", (3.5, None, [1, 2, 3]), (), ("one",), {"k": (1, 2)}, True))
