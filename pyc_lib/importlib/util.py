# pyc shim for `importlib.util` (issues/196): decode_source only.
#
# CPython's decode_source finds the source encoding as tokenize does (a
# UTF-8 BOM, or a coding cookie on the first or second line), decodes, and
# translates "\r\n" and "\r" to "\n". pyc's str is UTF-8 (issues/203), so
# UTF-8 and ASCII sources decode as they are and Latin-1 is converted byte
# by byte. Any other encoding raises LookupError, which CPython would
# decode. Bytes that are invalid in the encoding are not detected (CPython
# raises UnicodeDecodeError).


def _normal_name(enc):
    # tokenize._get_normal_name
    e = enc[:12].lower().replace("_", "-")
    if e == "utf-8" or e.startswith("utf-8-"):
        return "utf-8"
    if (e == "latin-1" or e == "iso-8859-1" or e == "iso-latin-1" or
            e.startswith("latin-1-") or e.startswith("iso-8859-1-") or
            e.startswith("iso-latin-1-")):
        return "iso-8859-1"
    return enc


def _is_name_char(c):
    return c.isalnum() or c == "_" or c == "-" or c == "."


# The cookie of one line, or "": tokenize's
# r'^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)'.
def _find_cookie(line):
    i = 0
    n = len(line)
    while i < n and (line[i] == " " or line[i] == "\t" or line[i] == "\f"):
        i += 1
    if i >= n or line[i] != "#":
        return ""
    at = line.find("coding", i)
    while at >= 0:
        j = at + 6
        if j < n and (line[j] == ":" or line[j] == "="):
            j += 1
            while j < n and (line[j] == " " or line[j] == "\t"):
                j += 1
            k = j
            while k < n and _is_name_char(line[k]):
                k += 1
            if k > j:
                return line[j:k]
        at = line.find("coding", at + 1)
    return ""


# tokenize's blank_re: blank, or a comment.
def _is_blank(line):
    s = line.lstrip(" \t\f")
    return s == "" or s[0] == "#" or s[0] == "\r" or s[0] == "\n"


# The coding cookie of the first two lines, normalized, or "".
def _cookie(text):
    lines = text.split("\n", 2)
    enc = _find_cookie(lines[0])
    if enc == "" and _is_blank(lines[0]) and len(lines) > 1:
        enc = _find_cookie(lines[1])
    if enc == "":
        return ""
    return _normal_name(enc)


# Latin-1 bytes as pyc's UTF-8 str: each byte is its own code point.
def _latin1(b):
    out = []
    for c in b:
        if c < 128:
            out.append(c)
        else:
            out.append(0xc0 | (c >> 6))
            out.append(0x80 | (c & 0x3f))
    return bytes(out).decode()


def decode_source(source_bytes):
    bom = source_bytes[:3] == b"\xef\xbb\xbf"
    if bom:
        source_bytes = source_bytes[3:]
    text = source_bytes.decode()
    enc = _cookie(text)
    if bom and enc != "" and enc != "utf-8":
        raise SyntaxError("encoding problem: utf-8")
    if enc == "iso-8859-1":
        text = _latin1(source_bytes)
    elif enc != "" and enc != "utf-8" and enc != "ascii" and enc != "us-ascii":
        raise LookupError("pyc: source encoding " + repr(enc) + " is not supported")
    return text.replace("\r\n", "\n").replace("\r", "\n")
