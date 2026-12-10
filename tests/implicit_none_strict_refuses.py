# issues/171: under --strict pyc keeps CPython's implicit None. It used to
# turn ifa_no_implicit_none ON, which dropped the fall-off None arm, and FA
# then folded the return to the one explicit value: f([0]) printed 1 where
# CPython prints None, silently. Strict then refused the {int, None} return;
# since issues/048 (2026-12-10) it is represented exactly (an int and a None
# flag), so strict compiles it and prints CPython's None, 1.
def f(x):
    for k in x:
        if k:
            return 1

print(f([0]))
print(f([1]))
