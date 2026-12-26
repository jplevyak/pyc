class P:
    def __init__(self): self.pos = 0; self.stack = []
    def push(self, a): self.stack.append(a)
    def add(self, a):
        y = self.stack.pop(); x = self.stack.pop(); self.stack.append(x + y + a)
    def mul(self, a):
        y = self.stack.pop(); x = self.stack.pop(); self.stack.append(x * y)
    def jmp(self, a): self.pos += a
    def run(self, code):
        ops = [self.push, self.add, self.mul, self.jmp]
        while self.pos < len(code):
            op, a = code[self.pos]
            self.pos += 1
            ops[op](a)
        return self.stack
print(P().run([(0, 3), (0, 4), (1, 0), (3, 1), (0, 99), (0, 5), (2, 0)]))
