# pyc shim for the standard `shlex` module (issues/207): split, quote and
# join. split is CPython's shlex.read_token with whitespace_split set, as
# shlex.split runs it. The `shlex` lexer class is not provided.

_SAFE = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_@%+=:,./-"


def split(s, comments=False, posix=True):
    if s is None:
        raise ValueError("s argument must not be None")
    out = []
    n = len(s)
    pos = 0
    state = " "  # " ", "a" (in a word), a quote character, or "\\"
    while True:
        # One token.
        token = ""
        quoted = False
        escapedstate = " "
        eof = False
        while True:
            c = s[pos] if pos < n else ""
            pos += 1
            if state == " ":
                if c == "":
                    eof = True
                    break
                elif c in " \t\r\n":
                    if token or (posix and quoted):
                        break
                elif comments and c == "#":
                    while pos < n and s[pos] != "\n":
                        pos += 1
                    pos += 1
                elif posix and c == "\\":
                    escapedstate = "a"
                    state = c
                elif c == "'" or c == '"':
                    if not posix:
                        token = c
                    state = c
                else:
                    token = c
                    state = "a"
            elif state == "'" or state == '"':
                quoted = True
                if c == "":
                    raise ValueError("No closing quotation")
                if c == state:
                    if not posix:
                        token += c
                        state = " "
                        break
                    state = "a"
                elif posix and c == "\\" and state == '"':
                    escapedstate = state
                    state = c
                else:
                    token += c
            elif state == "\\":
                if c == "":
                    raise ValueError("No escaped character")
                # Within quotes only the quote or the escape can be escaped.
                if escapedstate == '"' and c != state and c != escapedstate:
                    token += state
                token += c
                state = escapedstate
            else:
                if c == "":
                    eof = True
                    break
                elif c in " \t\r\n":
                    state = " "
                    if token or (posix and quoted):
                        break
                elif comments and c == "#":
                    while pos < n and s[pos] != "\n":
                        pos += 1
                    pos += 1
                    if posix:
                        state = " "
                        if token or quoted:
                            break
                elif posix and (c == "'" or c == '"'):
                    state = c
                elif posix and c == "\\":
                    escapedstate = "a"
                    state = c
                else:
                    token += c
        if token or (posix and quoted):
            out.append(token)
        elif eof:
            break
        if eof:
            break
    return out


def quote(s):
    if not s:
        return "''"
    for c in s:
        if c not in _SAFE:
            return "'" + s.replace("'", "'\"'\"'") + "'"
    return s


def join(split_command):
    return " ".join([quote(arg) for arg in split_command])
