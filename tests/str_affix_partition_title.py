# issues/207: str methods. startswith/endswith with a tuple compared the
# tuple's elements with characters and answered False, silently.
s = "Hello World foo"
print(s.startswith(("a", "He")), s.startswith(("a", "b")), s.endswith(("x", "foo")), s.startswith(()))
print(s.startswith("World", 6), s.startswith("World", 6, 10), s.endswith("World", 0, 11), s.endswith("foo", -3))
print("abc".startswith("", 3), "abc".startswith("", 4), "abc".endswith("", 4), "".startswith(""), "abc".startswith("abcd"))
print("abc".startswith("b", -2), "abc".endswith("ab", 0, -1), "aba".endswith("aba", 1))
print(s.removeprefix("Hello "), s.removeprefix("x"), s.removesuffix(" foo"), s.removesuffix(""), "aa".removesuffix("a"))
print(s.partition(" "), s.rpartition(" "), "abc".partition("x"), "abc".rpartition("x"))
print("a::b::c".partition("::"), "a::b::c".rpartition("::"))
print("they're bill's friends 3rd x".title(), "HELLO wORLD".title(), "ABC".casefold())
try:
    "abc".partition("")
except ValueError as e:
    print(e)
