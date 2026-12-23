import sys, io
s = io.StringIO()
old = sys.stdout
sys.stdout = s
print("hidden")
sys.stdout = old
print(repr(s.getvalue()))

class Upper:
    def __init__(self, to): self.to = to
    def write(self, text):
        self.to.write(text.upper())
        return len(text)

def shout(*words):
    print("-".join(words))

sys.stdout = Upper(old)
shout("a", "b")
print("err", file=old)
sys.stdout = old
shout("c", "d")
