import ast

def report(src, name):
    try:
        ast.parse(src, name)
        print("parsed")
    except SyntaxError as s:
        print("*ERROR* {}:{}: {}".format(name, str(s.lineno), s.msg))
        print(s.offset, s.end_lineno, s.end_offset, repr(s.text))
        print(str(s))

report("x = 1\n", "ok.py")
report("x = 1\ndef f(:\n    pass\n", "dir/bad.py")
report("a = (1,\n", "unclosed.py")

e = SyntaxError("plain")
print(e.msg, e.lineno, e.filename, str(e))
e = SyntaxError("four", ("m.py", 3, 5, "abc\n"))
print(e.msg, e.lineno, e.offset, e.end_lineno, str(e))
