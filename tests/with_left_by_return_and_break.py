class CM:
    def __init__(self, n):
        self.n = n
    def __enter__(self):
        print("enter", self.n)
        return self
    def __exit__(self, t, v, tb):
        print("exit", self.n, v)
        if self.n == 9:
            raise IndexError("nine")
        return False
def outer():
    with CM(1):
        def inner(x):
            return x + 1
        for i in range(2):
            with CM(2):
                if i == 0:
                    continue
                return inner(5)
def two():
    with CM(3), CM(9):
        return 1
def three():
    for i in range(2):
        with CM(4):
            with CM(9):
                break
    print("not reached")
def four():
    with CM(5):
        with CM(9):
            raise ValueError("lost")
print(outer())
for f in (two, three, four):
    try:
        f()
    except IndexError as e:
        print("K", e)
