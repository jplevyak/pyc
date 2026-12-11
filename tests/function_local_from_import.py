# issues/196: `from M import name` inside a function body. The name is M's
# own global; the function's local-marking loop made it a local of the
# function, and since M's code runs in its own init function (362ab246)
# that local was never assigned: "'double' is used before assignment on
# every path". Plain, aliased, relative, a data global, and across a circular import.
def f(n):
    from local_import_pkg.helpers import double
    return double(n)


def g(n):
    from local_import_pkg import user
    return user.run(n) + user.limit()


print(f(3))
print(g(4))
print(f(5), g(1))
