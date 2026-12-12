# issues/196: a function whose `except` clause ends in a call that can only
# raise (`sys.exit`, a helper that raises) does not fall off the end, so its
# result is never None. The walk reached the call's exception check before
# the call's edge existed and took both branches, so the fall-off None
# joined the return type, and a caller reading the result saw {None, T}:
# shedskin's parse_file, whose result was visited as `None | Module`.
import sys


class Node:
    def __init__(self, v):
        self.v = v


def make(k):
    if k == 2:
        raise SyntaxError("bad input")
    return Node(k)


def die(code):
    raise SystemExit(code)


def parse_exit(k):
    try:
        return make(k)
    except SyntaxError as s:
        print("*ERROR*", s.msg)
        sys.exit(1)


def parse_helper(k):
    try:
        return make(k)
    except SyntaxError:
        die(2)


class Visitor:
    # shedskin's ast_utils.BaseNodeVisitor.visit: the method is looked up by
    # a name built from the node's class. With a None arm the name was not
    # known at compile time, and getattr was refused.
    def visit(self, node):
        method = "visit_" + node.__class__.__name__
        visitor = getattr(self, method, None)
        return visitor(node)

    def visit_Node(self, node):
        return "Node " + str(node.v)


v = Visitor()
print(v.visit(parse_exit(0)))
print(v.visit(parse_helper(1)))
try:
    parse_helper(2)
except SystemExit as e:
    print("exit", e.code)
try:
    parse_exit(2)
    print("unreached")
except SystemExit as e:
    print("exit", e.code)
