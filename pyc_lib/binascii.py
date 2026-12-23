# pyc shim for the standard `binascii` module (issues/207): base64, hex and
# crc32, with CPython 3.12's behaviour on malformed input (binascii.c).
# Not provided: uuencoding, quoted-printable and crc_hqx.

class Error(ValueError):
    pass


class Incomplete(Exception):
    pass


_B64 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_HEX = b"0123456789abcdef"


# The bytes of a bytes-like argument.
def _buffer(s):
    if isinstance(s, (bytes, bytearray)):
        return bytes(s)
    raise TypeError("a bytes-like object is required, not '" + type(s).__name__ + "'")


# As _buffer, or an ASCII string.
def _ascii_buffer(s):
    if isinstance(s, str):
        for c in s:
            if ord(c) >= 128:
                raise ValueError("string argument should contain only ASCII characters")
        return s.encode("ascii")
    if isinstance(s, (bytes, bytearray)):
        return bytes(s)
    raise TypeError("argument should be bytes, buffer or ASCII string, not '" + type(s).__name__ + "'")


def b2a_base64(data, *, newline=True):
    s = _buffer(data)
    n = len(s)
    out = []
    i = 0
    while i + 2 < n:
        v = (s[i] << 16) | (s[i + 1] << 8) | s[i + 2]
        out.append(_B64[v >> 18])
        out.append(_B64[(v >> 12) & 63])
        out.append(_B64[(v >> 6) & 63])
        out.append(_B64[v & 63])
        i += 3
    if n - i == 1:
        v = s[i]
        out.append(_B64[v >> 2])
        out.append(_B64[(v & 3) << 4])
        out.append(61)
        out.append(61)
    elif n - i == 2:
        v = (s[i] << 8) | s[i + 1]
        out.append(_B64[v >> 10])
        out.append(_B64[(v >> 4) & 63])
        out.append(_B64[(v & 15) << 2])
        out.append(61)
    if newline:
        out.append(10)
    return bytes(out)


def _b64_value(c):
    if c >= 65 and c <= 90:
        return c - 65
    if c >= 97 and c <= 122:
        return c - 71
    if c >= 48 and c <= 57:
        return c + 4
    if c == 43:
        return 62
    if c == 47:
        return 63
    return 64


def a2b_base64(data, *, strict_mode=False):
    s = _ascii_buffer(data)
    n = len(s)
    out = []
    if strict_mode and n > 0 and s[0] == 61:
        raise Error("Leading padding not allowed")
    quad = 0
    left = 0
    pads = 0
    padding_started = False
    for i in range(n):
        c = s[i]
        if c == 61:
            padding_started = True
            if strict_mode and quad == 0:
                raise Error("Excess padding not allowed")
            if quad >= 2:
                pads += 1
                if quad + pads >= 4:
                    if strict_mode and i + 1 < n:
                        raise Error("Excess data after padding")
                    return bytes(out)
            continue
        v = _b64_value(c)
        if v == 64:
            if strict_mode:
                raise Error("Only base64 data is allowed")
            continue
        if strict_mode and padding_started:
            raise Error("Discontinuous padding not allowed")
        pads = 0
        if quad == 0:
            quad = 1
            left = v
        elif quad == 1:
            quad = 2
            out.append((left << 2) | (v >> 4))
            left = v & 15
        elif quad == 2:
            quad = 3
            out.append((left << 4) | (v >> 2))
            left = v & 3
        else:
            quad = 0
            out.append((left << 6) | v)
            left = 0
    if quad == 1:
        raise Error("Invalid base64-encoded string: number of data characters (" + str(len(out) // 3 * 4 + 1) +
                    ") cannot be 1 more than a multiple of 4")
    if quad != 0:
        raise Error("Incorrect padding")
    return bytes(out)


def hexlify(data):
    out = []
    for c in _buffer(data):
        out.append(_HEX[c >> 4])
        out.append(_HEX[c & 15])
    return bytes(out)


def _hex_value(c):
    if c >= 48 and c <= 57:
        return c - 48
    if c >= 97 and c <= 102:
        return c - 87
    if c >= 65 and c <= 70:
        return c - 55
    return -1


def unhexlify(hexstr):
    s = _ascii_buffer(hexstr)
    if len(s) % 2:
        raise Error("Odd-length string")
    out = []
    for i in range(0, len(s), 2):
        hi = _hex_value(s[i])
        lo = _hex_value(s[i + 1])
        if hi < 0 or lo < 0:
            raise Error("Non-hexadecimal digit found")
        out.append(hi * 16 + lo)
    return bytes(out)


b2a_hex = hexlify
a2b_hex = unhexlify


def _make_crc_table():
    t = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0xEDB88320 if c & 1 else c >> 1
        t.append(c)
    return t


_crc_table = _make_crc_table()


def crc32(data, value=0):
    c = (value & 0xFFFFFFFF) ^ 0xFFFFFFFF
    for b in _buffer(data):
        c = _crc_table[(c ^ b) & 255] ^ (c >> 8)
    return c ^ 0xFFFFFFFF
