class A:
    @property
    def bad(self): raise AttributeError("no bad")
    @property
    def worse(self): raise ValueError("worse")
    @property
    def seen(self):
        print("called")
        return 3
a = A()
print(hasattr(a, "bad"))
print(getattr(a, "bad", 7))
print(hasattr(a, "seen"), getattr(a, "seen", 8))
try: print(hasattr(a, "worse"))
except ValueError as e: print("VE", e)
