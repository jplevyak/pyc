# isinstance(x, (A, B)) with x read from a module global: the branch for a
# true answer was never compiled, and the program went on without it.
class GX(BaseException): pass
class HX(GX): pass
slot = None
def close():
    global slot
    if not isinstance(slot, (GX, StopIteration)):
        raise slot
    slot = None
g = GX() if len("abc") == 3 else HX()
slot = g
close()
print(slot is None)

def pick():
    if isinstance(slot, (KeyError, GX)):
        return "first"
    return "second"
print(pick())
slot = HX()
print(pick())
