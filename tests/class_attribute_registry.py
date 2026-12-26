# issues/173 item 1: a list, a name and a dict kept on the class and read through self.
class Reg:
    items = []
    last = None
    names = {}
    def __init__(self, name):
        self.name = name
        Reg.items = Reg.items + [name]
        Reg.last = name
        Reg.names[name] = len(Reg.items)
    def show(self):
        return self.items, self.last, self.names
r = Reg("a")
s = Reg("b")
print(r.show())
print(s.show(), len(r.items))
