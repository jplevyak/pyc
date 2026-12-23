class A:
    def __pow__(self, o):
        raise ValueError("no power")


try:
    print("result", A() ** 2)
except ValueError as e:
    print("ValueError", e)
