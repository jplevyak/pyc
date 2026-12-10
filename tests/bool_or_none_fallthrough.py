# ifa/issues/118 minimal repro, reduced from shedskin_examples/chess (377
# lines -> 7) by delta-debugging.
#
# `f` returns False on one path and falls off the end -- implicit None --
# on another, so its result is {bool, None}. bool is 1 byte and None was
# pointer-sized, so determine_layouts refused the slot ("mixes 1- and 8-byte
# members"). chess's rowAttack has exactly this shape, flowing through the
# nonpawnWhiteAttacks lambda's closure slot.
#
# Fixed by issues/048 (2026-12-10): {None, S} for one numeric S is S and a
# None flag (_CG_opt<S> in C, {S, i8} in LLVM), sized from its
# representation.
#
def f(xs):
    for k in xs:
        if k:
            return False
    # falls off the end -> None

print(f([0, 1]))
