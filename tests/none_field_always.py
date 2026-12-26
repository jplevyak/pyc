class A:
    def __init__(self): self.b = None
    def run(self): return self.b.go()
class B:
    def go(self): return 1
a = A()
if len("ab") == 3: a.b = B()
try: a.run()
except AttributeError as e: print(e)
o = None
try: o.foo
except AttributeError as e: print(e)
