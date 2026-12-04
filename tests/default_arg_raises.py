# A parameter default runs when the def runs, in the enclosing scope, so an
# exception raised in it reaches the enclosing try. Its check jumped to the new
# function's return label (a goto across functions), which crashed pyc;
# issues/175's operator checks made sudoku2's `vals=9 * [True]` hit it.
import sys
def g():
    if len(sys.argv) < 3:
        raise ValueError("g raised")
    return 6
def outer(k):
    try:
        def f(x=g(), y=k * 2):
            return str(x + y)
        return f()
    except ValueError as e:
        return str(e)
print(outer(1))
try:
    h = lambda z=7 // (len(sys.argv) - 1): z
    print(h())
except ZeroDivisionError:
    print("lambda default raised")
