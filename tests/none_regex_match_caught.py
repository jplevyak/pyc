import re
def num(s):
    try: return int(re.match(r"\d+", s).group())
    except AttributeError: return -1
print(num("12a"), num("x"))
