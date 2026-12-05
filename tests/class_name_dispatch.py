# issues/219: __name__ of a class value, a constant for one class and read
# from the class object for a union -- shedskin's visitor builds its method
# name this way: "visit_" + node.__class__.__name__.
import sys

class Name:
    pass

class BinOp:
    pass

for node in [Name(), BinOp(), Name()]:
    print("visit_" + node.__class__.__name__, type(node).__name__)
c = Name if len(sys.argv) > 5 else BinOp
print(c.__name__, Name.__name__)
