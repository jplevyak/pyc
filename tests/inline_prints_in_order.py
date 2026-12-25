def show(a):
    print(a)


def blank_first(a):
    print()
    print(a)


def ends(a):
    print(a, end="")
    print("|", end="")
    print()


def result(a):
    print("in")
    print(a)
    return 7


show(5)
show(())
blank_first(5)
blank_first(())
ends("s")
ends(())
print(result(3), result(()))
