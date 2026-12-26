# issues/256: super().__new__ that means another class for a subclass is refused.
class M1:
    def __new__(cls):
        print("M1")
        return super().__new__(cls)
class M2:
    def __new__(cls):
        print("M2")
        return super().__new__(cls)
class C(M1, M2): pass
C()
