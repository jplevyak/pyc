class A:
    @staticmethod
    def g(n):
        for i in range(n): yield i
    @classmethod
    def h(cls, n):
        for i in range(n): yield (cls.__name__, i)
class B:
    @staticmethod
    def g(n): yield n * 10
    @classmethod
    def h(cls, n): yield ("b", n)
for o in [A(), B()]:
    print(list(o.g(2)), list(o.h(2)))
