# issues/224: a run-time isinstance read the class tag of a None operand and
# segfaulted. `o` is a global, so both loops see {A, B, None}.
class A:
    pass


class B:
    pass


for o in [A(), B()]:
    print(isinstance(o, A))
for o in [A(), None]:
    print(isinstance(o, A))
