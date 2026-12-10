# oct(), and ImportError / ModuleNotFoundError raised and caught by a program
# (issues/196: shedskin's module finder raises one, its caller catches the
# other; its C++ string escaper uses oct and str.zfill).
for i in (0, 1, 7, 8, 9, 64, 255, 4096, -1, -8, -255):
    print(i, oct(i), oct(i)[2:].zfill(3))
for z in ("", "7", "-7", "+7", "-", "12345", "x"):
    print(repr(z.zfill(3)), repr(z.zfill(0)))


def find(name):
    if name != "found":
        raise ModuleNotFoundError("No module named '%s'" % name)
    return name


for n in ("found", "missing"):
    try:
        print(find(n))
    except ImportError as e:
        print("ImportError:", e)

try:
    raise ImportError("plain")
except ModuleNotFoundError:
    print("wrong: a plain ImportError is not a ModuleNotFoundError")
except ImportError as e:
    print("ImportError:", e)
print(issubclass(ModuleNotFoundError, ImportError), issubclass(ImportError, Exception))
