# heapq.merge, nlargest and nsmallest (issues/207).
import heapq
import itertools


def gen(a, b, step):
    for i in range(a, b, step):
        print("fetch", i)
        yield i


print(list(heapq.merge([1, 4, 7], [2, 3, 9], [], [0, 4])))
print(list(heapq.merge([9, 5, 1], [8, 5, 2], reverse=True)))
print(list(heapq.merge(["dog", "horse"], ["cat", "fish", "kangaroo"], key=len)))
# Stable in both directions: ties keep the order of the inputs.
print(list(heapq.merge([(1, "a"), (2, "a")], [(1, "b"), (2, "b")], key=lambda t: t[0])))
print(list(heapq.merge([(2, "a"), (1, "a")], [(2, "b"), (1, "b")], key=lambda t: t[0], reverse=True)))
print(list(heapq.merge([], [3])), list(heapq.merge([2, 5])))
# Lazy: one value of each input is read ahead.
for x in heapq.merge(gen(0, 6, 2), gen(1, 4, 2)):
    print("got", x)
print(list(itertools.islice(heapq.merge(itertools.count(0, 2), itertools.count(1, 2)), 5)))

data = [5, 1, 8, 3, 8, 2]
print(heapq.nlargest(2, data), heapq.nsmallest(2, data), heapq.nlargest(1, data), heapq.nsmallest(1, data))
print(heapq.nlargest(0, data), heapq.nsmallest(-1, data), heapq.nlargest(99, data), data)
words = ["bb", "a", "cc", "ddd", "e"]
print(heapq.nlargest(3, words, key=len), heapq.nsmallest(3, words, key=len))
print(heapq.nlargest(2, (x * x for x in range(5))), heapq.nsmallest(2, {"q": 1, "b": 2}))
