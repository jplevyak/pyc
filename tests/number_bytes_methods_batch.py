# issues/207: int, float and bytes methods, three-argument pow.
for n in [0, 1, 37, -37, 255, 256, 9223372036854775807, -9223372036854775807 - 1, -1]:
    print(n.bit_length(), end=" ")
print((5).is_integer(), (7).as_integer_ratio(), (3).conjugate())
print((1000).to_bytes(2, "big"), (1000).to_bytes(4, "little"), (-2).to_bytes(2, "big", signed=True), (7).to_bytes(), (0).to_bytes(0, "big"))
for v, n, sg in [(256, 1, False), (128, 1, True), (-129, 1, True), (-1, 2, False), (-1, 0, True)]:
    try:
        print(v.to_bytes(n, "big", signed=sg))
    except OverflowError as e:
        print(e)
print((127).to_bytes(1, "big", signed=True), (-128).to_bytes(1, "big", signed=True))
print(int.from_bytes(b"\x03\xe8", "big"), int.from_bytes(b"\x03\xe8", "little"), int.from_bytes(b"\xff\xfe", "big", signed=True), int.from_bytes([1, 0]), int.from_bytes(b""))
print(int.from_bytes(b"\x7f" + b"\xff" * 7, "big"), int.from_bytes(b"\x80" + b"\x00" * 7, "big", signed=True), int.from_bytes(b"\x00" * 9 + b"\x05", "big"))
print((2.0).is_integer(), (2.5).is_integer(), float("inf").is_integer(), float("nan").is_integer(), (-1e300).is_integer())
print((0.5).as_integer_ratio(), (-3.75).as_integer_ratio(), (0.1).as_integer_ratio(), (4.0).as_integer_ratio())
for x in [0.5, 1.0, -0.1, 3.14159, 0.0, -0.0, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308, float("inf"), float("-inf"), float("nan")]:
    print(x.hex(), end=" ")
print((1.5).conjugate())
print(bytes.fromhex("6162"), bytes.fromhex(" DE ad\tbe ef "), b"ab\x00".hex(), bytes.fromhex(""))
for h in ["6", "6 1", "zz", "61 6g"]:
    try:
        print(bytes.fromhex(h))
    except ValueError as e:
        print(e)
print(pow(3, 4, 5), pow(2, 100, 1000000007), pow(-3, 3, 7), pow(3, 3, -7), pow(5, 0, 1), pow(3, -1, 11), pow(2, -3, 7))
print(pow(1234567890123456789, 987654321, 9223372036854775783), pow(2, 10), pow(2.0, 3))
for ex, m in [(2, 0), (-1, 4)]:
    try:
        print(pow(2, ex, m))
    except ValueError as err:
        print(err)
print(b"abc".startswith((b"x", b"ab")), b"abc".startswith(b"b", 1), b"abc".endswith(b"bc"), b"abc".endswith((b"a", b"b")), b"abc".endswith(b"b", 0, -1))
