for s in ["", "a", "ab", "abc"]:
    for w in range(0, 9):
        print(repr(s.center(w)), s.center(w, "*"), end=" ")
    print()
