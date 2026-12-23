# pyc shim for the standard `base64` module (issues/207), CPython 3.12's
# functions except a85encode/a85decode and the file-based encode/decode.
import binascii

_B32 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
_B32HEX = b"0123456789ABCDEFGHIJKLMNOPQRSTUV"
_B85 = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~"


# `s` with every a[i] replaced by b[i].
def _replace2(s, a, b):
    out = []
    for c in s:
        if c == a[0]:
            out.append(b[0])
        elif c == a[1]:
            out.append(b[1])
        else:
            out.append(c)
    return bytes(out)


def b64encode(s, altchars=None):
    encoded = binascii.b2a_base64(s, newline=False)
    if altchars is not None:
        assert len(altchars) == 2, repr(altchars)
        return _replace2(encoded, b"+/", altchars)
    return encoded


def b64decode(s, altchars=None, validate=False):
    data = binascii._ascii_buffer(s)
    if altchars is not None:
        alt = binascii._ascii_buffer(altchars)
        assert len(alt) == 2, repr(alt)
        data = _replace2(data, alt, b"+/")
    return binascii.a2b_base64(data, strict_mode=validate)


def standard_b64encode(s):
    return b64encode(s)


def standard_b64decode(s):
    return b64decode(s)


def urlsafe_b64encode(s):
    return _replace2(b64encode(s), b"+/", b"-_")


def urlsafe_b64decode(s):
    return b64decode(_replace2(binascii._ascii_buffer(s), b"-_", b"+/"))


def _b32encode(alphabet, s):
    data = binascii._buffer(s)
    leftover = len(data) % 5
    if leftover:
        data = data + b"\0" * (5 - leftover)
    out = []
    for i in range(0, len(data), 5):
        c = 0
        for j in range(5):
            c = (c << 8) | data[i + j]
        for shift in range(35, -1, -5):
            out.append(alphabet[(c >> shift) & 31])
    pad = 0
    if leftover == 1:
        pad = 6
    elif leftover == 2:
        pad = 4
    elif leftover == 3:
        pad = 3
    elif leftover == 4:
        pad = 1
    for i in range(len(out) - pad, len(out)):
        out[i] = 61
    return bytes(out)


def _b32decode(alphabet, s, casefold, map01):
    data = binascii._ascii_buffer(s)
    total = len(data)
    if total % 8:
        raise binascii.Error("Incorrect padding")
    rev = [-1] * 256
    for i in range(32):
        rev[alphabet[i]] = i
        if casefold and alphabet[i] >= 65:
            rev[alphabet[i] + 32] = i
    if map01 is not None:
        m = binascii._ascii_buffer(map01)
        assert len(m) == 1, repr(m)
        rev[48] = rev[79]
        rev[49] = rev[m[0]]
    n = total
    while n > 0 and data[n - 1] == 61:
        n -= 1
    padchars = total - n
    out = []
    acc = 0
    for i in range(0, n, 8):
        acc = 0
        for j in range(i, min(i + 8, n)):
            v = rev[data[j]]
            if v < 0:
                raise binascii.Error("Non-base32 digit found")
            acc = (acc << 5) + v
        if i + 8 <= n:
            for shift in range(32, -1, -8):
                out.append((acc >> shift) & 255)
    if padchars not in (0, 1, 3, 4, 6):
        raise binascii.Error("Incorrect padding")
    if padchars:
        acc <<= 5 * padchars
        for k in range((43 - 5 * padchars) // 8):
            out.append((acc >> (32 - 8 * k)) & 255)
    return bytes(out)


def b32encode(s):
    return _b32encode(_B32, s)


def b32decode(s, casefold=False, map01=None):
    return _b32decode(_B32, s, casefold, map01)


def b32hexencode(s):
    return _b32encode(_B32HEX, s)


def b32hexdecode(s, casefold=False):
    return _b32decode(_B32HEX, s, casefold, None)


def b16encode(s):
    return binascii.hexlify(s).upper()


def b16decode(s, casefold=False):
    data = binascii._ascii_buffer(s)
    if casefold:
        data = data.upper()
    for c in data:
        if not ((c >= 48 and c <= 57) or (c >= 65 and c <= 70)):
            raise binascii.Error("Non-base16 digit found")
    return binascii.unhexlify(data)


def b85encode(b, pad=False):
    data = binascii._buffer(b)
    padding = -len(data) % 4
    if padding:
        data = data + b"\0" * padding
    out = []
    for i in range(0, len(data), 4):
        word = (data[i] << 24) | (data[i + 1] << 16) | (data[i + 2] << 8) | data[i + 3]
        for p in (52200625, 614125, 7225, 85, 1):
            out.append(_B85[word // p % 85])
    if padding and not pad:
        del out[len(out) - padding:]
    return bytes(out)


def b85decode(b):
    data = binascii._ascii_buffer(b)
    rev = [-1] * 256
    for i in range(85):
        rev[_B85[i]] = i
    padding = -len(data) % 5
    data = data + b"~" * padding
    out = []
    for i in range(0, len(data), 5):
        acc = 0
        for j in range(5):
            v = rev[data[i + j]]
            if v < 0:
                raise ValueError("bad base85 character at position " + str(i + j))
            acc = acc * 85 + v
        if acc > 0xFFFFFFFF:
            raise ValueError("base85 overflow in hunk starting at byte " + str(i))
        for shift in (24, 16, 8, 0):
            out.append((acc >> shift) & 255)
    if padding:
        del out[len(out) - padding:]
    return bytes(out)


def encodebytes(s):
    data = binascii._buffer(s)
    pieces = []
    for i in range(0, len(data), 57):
        pieces.append(binascii.b2a_base64(data[i:i + 57]))
    return b"".join(pieces)


def decodebytes(s):
    return binascii.a2b_base64(binascii._buffer(s))
