def pick(i): return "abc" if i else None
def lst(i): return [3, 1] if i else None
def dct(i): return {"a": 1} if i else None
for i in range(2):
    try: print(pick(i).upper())
    except AttributeError as e: print(e)
    try: x = lst(i); x.sort(); print(x)
    except AttributeError as e: print(e)
    try: print(dct(i).get("a"))
    except AttributeError as e: print(e)
