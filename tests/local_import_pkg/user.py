# Imports names inside function bodies from a module that imports this one
# (shedskin's infer.py and typestr.py do this). helpers is still being built
# when this module is, so the names do not exist yet; CPython binds them
# when run() is called.
def run(n):
    from .helpers import double, scaled as sc
    return double(n) + sc(n)


def limit():
    from .helpers import SCALE
    return SCALE
