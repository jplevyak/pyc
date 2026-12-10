print("init cyc_b")
from . import cyc_a
B = "b"
# cyc_a is partly initialized here: its A is bound, B_SEEN is not yet.
A_SEEN = cyc_a.A
