# A generator's coroutine handle crossed the C backend in a variable of the
# YIELDED type: a bool truncated the address, a float converted it.
def bools(n):
    for x in range(n):
        yield x > 2

def floats(n):
    for x in range(n):
        yield x / 2

def myany(it):
    for e in it:
        if e:
            return True
    return False

print(myany(bools(5)), list(bools(4)))
print(any(bools(5)), all(bools(5)))
print(list(floats(3)), max(floats(4)))
