def g(n):
    for i in range(n): yield i
    return n * 10
it = g(2)
while True:
    try: print(next(it))
    except StopIteration as e:
        print("ret", e.value)
        break
print(next(g(0), -1))
