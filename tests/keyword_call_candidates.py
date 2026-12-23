# A keyword call must find its function whatever else is in the program.
# An uncalled function with the same keyword names made `list.sort(key=...,
# reverse=...)`, called by sorted(), unresolvable: each candidate was tested
# at the parameter position of the candidate before it (ifa/226). Which ones
# survived depended on numbering, so several shapes are tried here.


def f(x, key=None):
    return sorted(x, key=key, reverse=True)


def star_key_reverse(*st, key=None, reverse=False):
    for v in st:
        a = key(v)
        yield v


def key_last(a, b, c, key=None):
    return key(a)


def reverse_first(reverse, *rest, key=None):
    return key(rest)


class Sorter:
    def sort(self, a, b, reverse=False, key=None):
        return (a, b, reverse, key is None)


print(f([5, 1, 8]), f(["bb", "a"], key=len))
print(Sorter().sort(1, key=None, b=2), Sorter().sort(b=1, a=2, reverse=True))
