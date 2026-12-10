# issues/196 Step 4, phase (1): shedskin's graph.parse_module only.
#
# Reads PROGRAM.py and every module it imports through shedskin's
# ModuleVisitor (an ast_utils.BaseNodeVisitor subclass), then prints, per
# module, the number of functions, classes and globals the visitor found.
# Compiled by pyc and run by CPython, the two outputs must match.
#
#   python3 phase1.py PROGRAM.py          # the oracle
#   pyc phase1.py && ./phase1 PROGRAM.py  # the port
#
# export.sh copies it to build/port/, beside the `shedskin` package.
import sys

from shedskin import driver


def main():
    options = driver.parse_args(["translate", "--silent", sys.argv[1]])
    ss = driver.Shedskin(options)
    ss.pre_analyze()
    for name in sorted(ss.gx.modules):
        mv = ss.gx.modules[name].mv
        print(name, len(mv.funcs), len(mv.classes), len(mv.globals), len(mv.lambdas))


main()
