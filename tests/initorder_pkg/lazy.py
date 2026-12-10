print("init lazy")
X = "x"
count = 0


def bump():
    global count
    count += 1
    return count
