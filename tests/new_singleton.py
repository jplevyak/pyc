# issues/256: a class that keeps one instance; __init__ runs again on it.
class Single:
    inst = None
    def __new__(cls):
        if cls.inst is None:
            cls.inst = super().__new__(cls)
            cls.inst.hits = 0
        return cls.inst
    def __init__(self):
        self.hits += 1
a = Single()
b = Single()
print(a is b, a.hits)
class Singleton:
    _instance = None
    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super().__new__(cls)
        return cls._instance
    def __init__(self, v=0, name="n"):
        self.v = v
        self.name = name
s = Singleton(1)
t = Singleton(2, name="q")
print(s is t, s.v, s.name, Singleton().v)
