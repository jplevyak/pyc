def show(t):
    if t is not None and issubclass(t, LookupError):
        return True
    return False
def cls(i):
    if i == 1: return ValueError
    if i == 2: return KeyError
    return IndexError
for i in range(1, 4):
    c = cls(i)
    print(c is ValueError, c == ValueError, issubclass(c, LookupError), show(c))
print(issubclass(KeyError, LookupError), issubclass(ValueError, LookupError))
class A: pass
class B(A): pass
def which(i):
    return [A, B, int][i] if i < 2 else B
NUM = (KeyError, IndexError)
for i in range(1, 4):
    c = cls(i)
    print(issubclass(c, NUM), issubclass(c, (ValueError, IndexError)), issubclass(c, Exception), issubclass(c, OSError))
print(issubclass(which(0), B), issubclass(which(1), A), issubclass(int, float), issubclass(bool, int), issubclass(A, object))

def kind(x):
    t = type(x)
    print(issubclass(t, LookupError), issubclass(t, Exception), t is KeyError, t.__name__)
for x in [ValueError("a"), KeyError("b"), IndexError("c")]:
    kind(x)
