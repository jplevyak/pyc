# pyc port of shedskin's command-line driver (issues/196 Step 1).
#
# Replaces upstream `shedskin/__init__.py` (`Shedskin.commandline`) for the
# `translate` subcommand only. argparse is out (issues/206), so the flags are
# read with getopt into `Options`, a plain class with one typed field per
# `options.X` that argparse would set, defaulting as argparse does. Every
# other line follows upstream `Shedskin.configure` / `translate`, minus
# `cmake`, `makefile` (`--compile`, `--run`, Makefile generation) and `stats`
# (`--collect-stats`). Run as `python3 -m shedskin.driver translate FILE`.
import getopt
import logging
import os
import pathlib
import sys
import time

from . import config, cpp, error, graph, infer, log


class Options(object):
    def __init__(self):
        self.subcmd = "translate"
        self.name = ""
        # types
        self.int32 = False
        self.int64 = False
        self.int128 = False
        self.float32 = False
        self.float64 = False
        # disable
        self.noassert = False
        self.nobounds = False
        self.nogc = False
        self.nowrap = False
        self.boost = False
        # compiler
        self.debug = 0
        self.extmod = False
        self.include_dirs = []
        self.link_dirs = []
        self.link_libs = []
        self.extra_lib = ""
        self.outputdir = ""
        self.retry = False
        self.silent = False
        self.traceback = False
        self.executable = False
        # translate
        self.flags = ""
        self.makefile = ""
        self.nomakefile = True  # Makefile generation is not ported
        self.collect_stats = False

    def __contains__(self, key):
        # upstream: `"name" in options` on an argparse.Namespace
        return key == "name" and self.name != ""


USAGE = "usage: shedskin translate [options] NAME"

SHORT = "bwd:eI:L:l:X:o:stxF:m:"
LONG = [
    "int32", "int64", "int128", "float32", "float64",
    "noassert", "nobounds", "nogc", "nowrap", "boost",
    "debug=", "extmod", "include-dirs=", "link-dirs=", "link-libs=",
    "extra-lib=", "outputdir=", "retry", "silent", "traceback", "executable",
    "flags=", "makefile=", "nomakefile",
]


def parse_args(argv):
    if not argv or argv[0] != "translate":
        print(USAGE)
        print("only the 'translate' subcommand is ported")
        sys.exit(2)
    try:
        opts, rest = getopt.gnu_getopt(argv[1:], SHORT, LONG)
    except getopt.GetoptError as e:
        print(USAGE)
        print("error: " + str(e))
        sys.exit(2)
    if len(rest) != 1:
        print(USAGE)
        sys.exit(2)
    o = Options()
    o.name = rest[0]
    for k, v in opts:
        if k == "--int32":
            o.int32 = True
        elif k == "--int64":
            o.int64 = True
        elif k == "--int128":
            o.int128 = True
        elif k == "--float32":
            o.float32 = True
        elif k == "--float64":
            o.float64 = True
        elif k == "--noassert":
            o.noassert = True
        elif k in ("-b", "--nobounds"):
            o.nobounds = True
        elif k == "--nogc":
            o.nogc = True
        elif k in ("-w", "--nowrap"):
            o.nowrap = True
        elif k == "--boost":
            o.boost = True
        elif k in ("-d", "--debug"):
            o.debug = int(v)
        elif k in ("-e", "--extmod"):
            o.extmod = True
        elif k in ("-I", "--include-dirs"):
            o.include_dirs.append(v)
        elif k in ("-L", "--link-dirs"):
            o.link_dirs.append(v)
        elif k in ("-l", "--link-libs"):
            o.link_libs.append(v)
        elif k in ("-X", "--extra-lib"):
            o.extra_lib = v
        elif k in ("-o", "--outputdir"):
            o.outputdir = v
        elif k == "--retry":
            o.retry = True
        elif k in ("-s", "--silent"):
            o.silent = True
        elif k in ("-t", "--traceback"):
            o.traceback = True
        elif k in ("-x", "--executable"):
            o.executable = True
        elif k in ("-F", "--flags"):
            o.flags = v
        elif k in ("-m", "--makefile"):
            o.makefile = v
        elif k == "--nomakefile":
            o.nomakefile = True
    return o


class Shedskin(object):
    """Main shedskin frontend class (translate only)"""

    def __init__(self, options):
        self.configure_log()
        self.gx = self.configure(options)
        self.gx.options = options
        if "name" in options:
            self.module_name = self.get_name(options.name)

    def configure_log(self):
        console = logging.StreamHandler(stream=sys.stdout)
        console.setFormatter(log.ShedskinFormatter())
        self.log = logging.getLogger(self.__class__.__name__)
        self.log.addHandler(console)
        self.log.setLevel(logging.INFO)
        self.infer_log = logging.getLogger("infer")
        self.infer_log.addHandler(console)
        self.infer_log.setLevel(logging.INFO)

    def get_name(self, module_path):
        path = pathlib.Path(module_path)
        if path.is_dir():
            self.log.error("module_path is a directory: '%s'", module_path)
            sys.exit(1)
        path = path.resolve()
        path_py = path.with_suffix(".py")
        if path.suffix == ".py" and path.is_file():
            pass
        elif path_py.is_file():
            path = path_py
        else:
            self.log.error("no such module: '%s'", path)
            sys.exit(1)
        self.gx.source_root = path.parent
        self.gx.module_path = path
        return path.stem

    def configure(self, args):
        gx = config.GlobalInfo(args)
        if args.nobounds:
            gx.bounds_checking = False
        if args.extmod:
            gx.executable_product = False
            gx.pyextension_product = True
        if args.debug:
            self.log.setLevel(logging.DEBUG)
            if args.debug >= 3:
                self.infer_log.setLevel(logging.DEBUG)
        if args.retry:
            gx.retry_maxiters = True
        if args.int32:
            gx.int32 = True
        if args.int64:
            gx.int64 = True
        if args.int128:
            gx.int128 = True
        if args.float32:
            gx.float32 = True
        if args.float64:
            gx.float64 = True
        if args.nogc:
            gx.nogc = True
        if args.nowrap:
            gx.wrap_around_check = False
        if args.boost:
            gx.boost = True
        if args.noassert:
            gx.assertions = False
        if args.nomakefile:
            gx.nomakefile = True
        if args.makefile:
            gx.makefile_name = args.makefile
        if args.flags:
            if not os.path.isfile(args.flags):
                self.log.error("no such file: '%s'", args.flags)
                sys.exit(1)
            gx.flags = args.flags
        if args.outputdir:
            if not os.path.exists(args.outputdir):
                os.makedirs(args.outputdir, exist_ok=True)
            gx.outputdir = args.outputdir
        if args.silent:
            gx.silent = True
            self.log.setLevel(logging.WARNING)
        if args.traceback:
            gx.backtrace = True
        if args.executable:
            gx.executable_product = True
        if args.extra_lib:
            gx.libdirs = [args.extra_lib] + gx.libdirs
        return gx

    def pre_analyze(self):
        if not self.gx.silent:
            print(">> reading Python")
        self.gx.main_module = graph.parse_module(self.module_name, self.gx)

    def translate(self):
        t0 = time.time()
        while True:
            try:
                self.pre_analyze()
                t0 = time.time()
                infer.analyze(self.gx, self.module_name)
                break
            except infer.MaxIterationsException:
                self.log.info("[restarting analysis]")
                self.gx = self.configure(self.gx.options)
                self.module_name = self.get_name(self.gx.options.name)
        cpp.generate_code(self.gx)
        error.print_errors()
        prebuild_secs = time.time() - t0
        self.log.info("\n[prebuild time: %.2f secs]\n" % prebuild_secs)


def main():
    sys.setrecursionlimit(100000)
    options = parse_args(sys.argv[1:])
    ss = Shedskin(options)
    ss.log.info("*** SHED SKIN Python-to-C++ Compiler 0.9.13 ***")
    ss.log.info(
        "Copyright 2005-2026 Mark Dufour and contributors; License GNU GPL version 3 (See LICENSE)"
    )
    ss.log.info("")
    ss.translate()


if __name__ == "__main__":
    main()
