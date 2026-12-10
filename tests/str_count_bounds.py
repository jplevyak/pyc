# str.count's optional start/end, normalized like a slice (shedskin's clear_block).
import re
s = "a\nb\nc\nd"
print(s.count("\n"), s.count("\n", 2), s.count("\n", 2, 5), s.count("\n", -3), s.count("\n", 0, -2))
print("abc".count(""), "abc".count("", 1), "abc".count("", 5), "abc".count("", 1, 2), "abc".count("", -1, 10))
print("aaaa".count("aa", 1), "abab".count("ab", 0, 3))

def clear_block(m: re.Match[str]) -> str:
    return m.string.count("\n", m.start(), m.end()) * "\n"

data = "a = 1\n#{\nfoo\n#}\nb = 2\n"
pat = re.compile(r"#{.*?#}[^\r\n]*$", re.MULTILINE | re.DOTALL)
print(repr(re.sub(pat, clear_block, data)))
