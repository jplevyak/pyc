# shlex.split, quote and join (issues/207).
import shlex

cases = ["a b  c", "a 'b c' d", 'a "b \\" c" d\\ e', "''", "a '' b", "a''b", 'x="1 2" y', "  lead trail  ", "",
         "# c", "a # b\nc", "a#b c", "\\'q", '"a\\b" "a\\\\b" \'a\\b\'', "tab\tnew\nline", "a;b|c>d", "é ü"]
for s in cases:
    print(repr(s), shlex.split(s), shlex.split(s, comments=True))
    if "\\'" not in s:
        print("  ", shlex.split(s, posix=False))
for s in ["a 'b", 'a "b', "a \\"]:
    try:
        print(shlex.split(s))
    except ValueError as e:
        print("ValueError", e)
for s in ["", "abc", "a b", "it's", "a/b.c:d,e=f+g%h@i-j_k", "$x", "é", "a\nb"]:
    print(shlex.quote(s))
cmd = ["echo", "hello world", "it's", ""]
print(shlex.join(cmd), shlex.split(shlex.join(cmd)) == cmd)
