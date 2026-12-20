# issues/196: the type of a class value is the metaclass `type`, which pyc
# does not represent. typeof used to fall back to the class's abstract
# INSTANCE, so `type(type([1, 2]))` was typed as a list with no creation
# point; on shedskin that fabricated list shared one element with every list
# it reached. It is refused instead (CPython prints "type").
def kind(node):
    return type(node)


t = kind([1, 2])
u = kind(t)
print(u.__name__)
