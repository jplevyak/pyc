# ifa/215: a type violation is backtracked to the merged CreationSet that
# supplies the offending type.
#
# Start-merged identity (PYC_CSDCPA1=2) puts the caller's `[]` and
# `parts = []` in one list CreationSet. `parts` holds str, so the loop's
# `v` is str and `chr(v)` refuses it. That list's element, {str}, is
# representable, so before ifa/215 nothing made it a split candidate, and
# the program failed with "illegal primitive argument type". The chr
# violation now walks back to it, and route 4 separates the two creation
# points.
def encode(xs):
    parts = []
    s = ""
    for v in xs:
        s = s + chr(v)
    parts.append(s)
    return parts

print(encode([]))
