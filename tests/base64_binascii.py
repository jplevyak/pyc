# base64 and binascii (issues/207).
import base64
import binascii

data = bytes(range(256))
for n in range(12):
    s = data[250 - n:250]
    e = [base64.b64encode(s), base64.b32encode(s), base64.b16encode(s), base64.b85encode(s), base64.b32hexencode(s),
         base64.urlsafe_b64encode(s), base64.b64encode(s, b"@$"), base64.b85encode(s, pad=True)]
    print(e)
    print(base64.b64decode(e[0]) == s, base64.b32decode(e[1]) == s, base64.b16decode(e[2]) == s,
          base64.b85decode(e[3]) == s, base64.b32hexdecode(e[4]) == s, base64.urlsafe_b64decode(e[5]) == s,
          base64.b64decode(e[6], altchars=b"@$") == s)
print(base64.b64decode("aGVsbG8="), base64.b64encode(bytearray(b"hi")), base64.standard_b64decode("aGk="))
print(base64.encodebytes(data[:100]), base64.decodebytes(b"aGVs\nbG8=\n"))
print(base64.b32decode("mzxw6===", casefold=True), base64.b32decode("0A1A====", map01="L"), base64.b16decode("ff0a", True))
# Not "abcd=": 3.12.4 began to refuse it when strict, and CI has 3.12.3.
for text in ["a", "ab", "abc", "ab=c", "ab==", "=abc", "ab=", "a!b=c=", "abcde", "", "====", "ab=\n="]:
    for strict in (False, True):
        try:
            print(repr(text), strict, base64.b64decode(text, validate=strict))
        except binascii.Error as err:
            print(repr(text), strict, "Error", err)
for text in ["A", "AAAAAAA1", "A=======", "AA======", "AAA====="]:
    try:
        print(text, base64.b32decode(text))
    except binascii.Error as err:
        print(text, "Error", err)
for text in ["~~~~~", "ab\"cd", "0"]:
    try:
        print(text, base64.b85decode(text))
    except ValueError as err:
        print(text, "ValueError", err)
for text in ["0", "0g", "0aFF"]:
    try:
        print(text, binascii.unhexlify(text))
    except binascii.Error as err:
        print(text, "Error", err)
try:
    base64.b16decode("ff")
except ValueError as err:
    print("ValueError", err)
print(binascii.hexlify(b"\x00\xff"), binascii.b2a_hex(b"az"), binascii.b2a_base64(b"x"), binascii.b2a_base64(b"x", newline=False))
print(binascii.crc32(b"hello"), binascii.crc32(b"lo", binascii.crc32(b"hel")), binascii.crc32(b""))
