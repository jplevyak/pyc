class P(tuple):
    def first(self):
        return self[0]

print(P((3, 4)).first())
