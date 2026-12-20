#!/usr/bin/env python3
"""Generate pyc_lib/ast.py from the running CPython's `ast` module.

pyc has no parser that produces CPython's AST, so pyc's `ast.parse` asks
CPython for it: it runs `python3 -I -c <DUMPER> <file>`, which parses the
file and writes the tree in the flat format below, and reads that back into
the node classes generated here (issues/196, Step 2).

Everything is generated from one source, the running interpreter's `ast`
module, so the classes, their readers and the dumper cannot drift apart.
The field types come from each class's docstring, which in CPython 3.12 is
its ASDL signature (`FunctionDef(identifier name, arguments args, stmt*
body, ...)`).

WHICH PYTHON. pyc targets CPython 3.12 (`TARGET_PYTHON` in test_pyc.py), so
this script is run with 3.12:

    python3.12 scripts/gen_ast_module.py > pyc_lib/ast.py

A pyc program's `ast.parse` runs whatever `python3` the machine has, from 3.12
on. Newer versions add node classes and fields, so the dumper writes exactly
the fields the generated classes have (`_FIELDS`, written into it here), in
their order, and refuses a class pyc does not have, or a newer field holding
anything but its default, as a SyntaxError at that node: the source uses
syntax past 3.12. The tree pyc builds, and `ast.dump`'s text, are therefore
3.12's whatever the machine runs (3.13's own `ast.dump` omits empty fields).

THE DUMP FORMAT, one token per line, in prefix order:

    Name 3 4 3 9        a node: class name, then lineno col_offset
                        end_lineno end_col_offset if the class has them
                        (-1 for None); then each field in `_fields` order
    -                   None
    [3                  a list of 3 items, which follow
    shello              a str (backslash, newline and CR escaped)
    i42                 an int; I<digits> one past int64, which pyc refuses
    f2.5                a float (repr)
    T / F               True / False
    b104,105            bytes, as decimal byte values
    E                   Ellipsis
    c<repr>             a complex number, which pyc refuses

The first line is `PYCAST <major>.<minor>`; a syntax error is reported as
`!<lineno>:<offset>:<message>` on the second line.
"""

import ast
import re
import sys

VERSION = "%d.%d" % sys.version_info[:2]

# Lib/ast.py's own deprecated aliases with an isinstance hook (`Num`,
# `Str`, ...) cannot be classes here: `isinstance(Constant(1), ast.Num)` is
# true in CPython. They are left out, so a use is a compile error.
SKIP = {"Num", "Str", "Bytes", "NameConstant", "Ellipsis", "_ast_Ellipsis"}

BUILTIN_KINDS = {"identifier", "string", "int", "constant"}

# The two list fields whose items CPython may set to None: `{**d}`'s key
# and a keyword-only argument without a default. Every other list's items
# are never None, so their readers never return it and their element type
# has no None in it.
OPTIONAL_ITEMS = {("Dict", "keys"), ("arguments", "kw_defaults")}

# Methods added to generated classes. `_docstring` is get_docstring's test
# "a str Constant": as a method, its receiver is a formal, so the analysis
# answers it per Constant CreationSet (one per value type, closed/224). Read
# through a local (`v = stmt.value; isinstance(v.value, str); v.value`) the
# second read merges every Constant's value type, which pyc cannot type.
EXTRA = {
    "expr": """
    def _docstring(self):
        return None
""",
    "Constant": """
    def _docstring(self):
        if isinstance(self.value, str):
            return self.value
        return None
""",
}


def node_classes():
    out = []
    for name in dir(ast):
        c = getattr(ast, name)
        if isinstance(c, type) and issubclass(c, ast.AST) and name not in SKIP:
            out.append(c)
    out.sort(key=lambda c: (len(c.__mro__), c.__name__))
    return out


def signature(c):
    """[(kind, quantifier, name)] from the ASDL docstring, or None."""
    doc = (c.__doc__ or "").split("\n")[0].strip()
    m = re.match(r"^(\w+)\((.*)\)$", doc)
    if m and m.group(1) == c.__name__:
        fields = []
        for part in m.group(2).split(", "):
            t, n = part.split(" ")
            q = ""
            if t[-1] in "?*":
                t, q = t[:-1], t[-1]
            fields.append((t, q, n))
        assert [f[2] for f in fields] == list(c._fields), (c, fields, c._fields)
        return fields
    if doc == c.__name__ and not c._fields:
        return []
    return None  # abstract (`expr = ...`) or deprecated


def main():
    classes = node_classes()
    sig = {c: signature(c) for c in classes}
    concrete = [c for c in classes if sig[c] is not None]
    # The ASDL type a concrete class belongs to: its base, unless the base
    # is AST itself (a product type such as `arguments`).
    def category(c):
        b = c.__bases__[0]
        return c.__name__ if b is ast.AST else b.__name__
    members = {}
    for c in concrete:
        members.setdefault(category(c), []).append(c)
    used = set()
    for c in concrete:
        for t, q, n in sig[c]:
            if t not in BUILTIN_KINDS:
                used.add(t)
    for t in used:
        assert t in members, t
    singleton = {c for c in concrete if not c._fields and not c._attributes}

    w = []
    p = w.append
    p("# GENERATED by scripts/gen_ast_module.py from CPython %s's ast module." % VERSION)
    p("# Do not edit; regenerate. See that script for the design (issues/196).")
    p("#")
    p("# pyc parses nothing itself here: ast.parse runs CPython on the source and")
    p("# reads back the tree it writes. Differences from CPython %s, each" % VERSION)
    p("# because pyc's objects have a fixed set of typed fields:")
    p("#  - a field omitted from a constructor is None, not absent (an int field is")
    p("#    0), and position attributes default to 0;")
    p("#  - `_fields`, `iter_fields`, `literal_eval` and the deprecated")
    p("#    `Num`/`Str`/`Bytes`/`NameConstant`/`Ellipsis` aliases are not provided;")
    p("#  - an Ellipsis constant's value is `_ELLIPSIS`, whose repr is `Ellipsis`;")
    p("#  - complex constants and ints past int64 raise SyntaxError.")
    p("import os")
    p("import subprocess")
    p("")
    p("PYCAST_VERSION = %r" % VERSION)
    p("")
    p("")
    p("class _EllipsisType(object):")
    p("    def __repr__(self):")
    p("        return \"Ellipsis\"")
    p("")
    p("")
    p("_ELLIPSIS = _EllipsisType()")
    p("")
    p("")
    for c in classes:
        name = c.__name__
        base = "object" if c is ast.AST else c.__bases__[0].__name__
        p("class %s(%s):" % (name, base))
        body = []
        s = sig[c]
        if c is ast.AST:
            body += ["    def _dump(self):", "        return \"AST()\"", "",
                     "    def _children(self):", "        return []"]
        elif s is not None:
            params = []
            for t, q, n in s:
                params.append("%s=%s" % (n, "0" if t == "int" else "None"))
            for a in c._attributes:
                params.append("%s=0" % a)
            if params:
                body.append("    def __init__(self, %s):" % ", ".join(params))
                for t, q, n in s:
                    body.append("        self.%s = %s" % (n, n))
                for a in c._attributes:
                    body.append("        self.%s = %s" % (a, a))
                body.append("")
            # dump: CPython's ast.dump with its defaults (annotate_fields,
            # no attributes, no indent). A field that is None is skipped,
            # as CPython skips an optional one that is None and an omitted
            # one; a constant's None is a value and is shown.
            body.append("    def _dump(self):")
            if not s:
                body.append("        return %r" % (name + "()"))
            else:
                body.append("        a = []")
                for t, q, n in s:
                    if t == "constant":
                        body.append("        a.append(%r + repr(self.%s))" % (n + "=", n))
                    elif t == "int":
                        body.append("        a.append(%r + repr(self.%s))" % (n + "=", n))
                    elif t in ("identifier", "string"):
                        if q == "*":
                            body.append("        if self.%s is not None:" % n)
                            body.append("            a.append(%r + \"[\" + \", \".join([repr(x) for x in self.%s]) + \"]\")" % (n + "=", n))
                        else:
                            body.append("        if self.%s is not None:" % n)
                            body.append("            a.append(%r + repr(self.%s))" % (n + "=", n))
                    elif q == "*":
                        item = ("\"None\" if x is None else x._dump()" if (name, n) in OPTIONAL_ITEMS
                                else "x._dump()")
                        body.append("        v_%s = self.%s" % (n, n))
                        body.append("        if v_%s is not None:" % n)
                        body.append("            a.append(%r + \"[\" + \", \".join([%s for x in v_%s]) + \"]\")" % (n + "=", item, n))
                    else:
                        body.append("        v_%s = self.%s" % (n, n))
                        body.append("        if v_%s is not None:" % n)
                        body.append("            a.append(%r + v_%s._dump())" % (n + "=", n))
                body.append("        return %r + \", \".join(a) + \")\"" % (name + "("))
            node_fields = [(t, q, n) for t, q, n in s if t not in BUILTIN_KINDS]
            if node_fields:
                body.append("")
                body.append("    def _children(self):")
                body.append("        c = []")
                for t, q, n in node_fields:
                    body.append("        v_%s = self.%s" % (n, n))
                    body.append("        if v_%s is not None:" % n)
                    if q == "*":
                        body.append("            for x in v_%s:" % n)
                        if (name, n) in OPTIONAL_ITEMS:
                            body.append("                if x is not None:")
                            body.append("                    c.append(x)")
                        else:
                            body.append("                c.append(x)")
                    else:
                        body.append("            c.append(v_%s)" % n)
                body.append("        return c")
        if name in EXTRA:
            if body:
                body.append("")
            body += EXTRA[name].strip("\n").split("\n")
        if not body:
            body = ["    pass"]
        w.extend(body)
        p("")
        p("")

    # Singletons, as CPython's parser shares one Load() etc.
    for c in concrete:
        if c in singleton:
            p("_%s = %s()" % (c.__name__.upper(), c.__name__))
    p("")
    p("")
    # The reader.
    p("class _Reader(object):")
    p("    def __init__(self, text):")
    p("        self.lines = text.split(\"\\n\")")
    p("        self.pos = 0")
    p("")
    p("    def next(self):")
    p("        line = self.lines[self.pos]")
    p("        self.pos += 1")
    p("        return line")
    p("")
    p("")
    p("def _unescape(s):")
    p("    if s.find(\"\\\\\") < 0:")
    p("        return s")
    p("    out = []")
    p("    i = 0")
    p("    n = len(s)")
    p("    while i < n:")
    p("        ch = s[i]")
    p("        if ch == \"\\\\\" and i + 1 < n:")
    p("            nx = s[i + 1]")
    p("            if nx == \"n\":")
    p("                out.append(\"\\n\")")
    p("            elif nx == \"r\":")
    p("                out.append(\"\\r\")")
    p("            else:")
    p("                out.append(nx)")
    p("            i += 2")
    p("        else:")
    p("            out.append(ch)")
    p("            i += 1")
    p("    return \"\".join(out)")
    p("")
    p("")
    p("def _read_str(r):")
    p("    t = r.next()")
    p("    if t == \"-\":")
    p("        return None")
    p("    return _unescape(t[1:])")
    p("")
    p("")
    p("def _read_int(r):")
    p("    t = r.next()")
    p("    if t[0] != \"i\":")
    p("        raise SyntaxError(\"pyc: ast int field holds \" + t)")
    p("    return int(t[1:])")
    p("")
    p("")
    p("def _read_opt_int(r):")
    p("    t = r.next()")
    p("    if t == \"-\":")
    p("        return None")
    p("    return int(t[1:])")
    p("")
    p("")
    p("def _read_list_str(r):")
    p("    t = r.next()")
    p("    if t == \"-\":")
    p("        return None")
    p("    out = []")
    p("    for i in range(int(t[1:])):")
    p("        out.append(_unescape(r.next()[1:]))")
    p("    return out")
    p("")
    p("")

    def read_scalar(t):
        return {"identifier": "_read_str(r)", "string": "_read_str(r)", "int": "_read_int(r)"}[t]

    def read_field(owner, t, q, n):
        if t in ("identifier", "string"):
            return "_read_list_str(r)" if q == "*" else "_read_str(r)"
        if t == "int":
            return "_read_int(r)"
        if q == "*":
            return ("_read_list_opt_%s(r)" if (owner, n) in OPTIONAL_ITEMS else "_read_list_%s(r)") % t
        return ("_read_opt_%s(r)" if q == "?" else "_read_%s(r)") % t

    # One reader per concrete class: the fields, after the header.
    for c in concrete:
        name = c.__name__
        s = sig[c]
        attrs = c._attributes
        p("def _read_node_%s(r, h):" % name)
        if c in singleton:
            p("    return _%s" % name.upper())
            p("")
            p("")
            continue
        kw = ", ".join("%s=int(h[%d])" % (a, i + 1) for i, a in enumerate(attrs))
        const = [n for t, q, n in s if t == "constant"]
        if const:
            # One construction per value type, so each Constant (or
            # MatchSingleton) CreationSet holds one type (route 4, closed/224).
            assert len(const) == 1 and s[0][0] == "constant", (name, s)
            rest = [read_field(name, t, q, n) for t, q, n in s[1:]]
            def build(v):
                args = [v] + rest + ([kw] if kw else [])
                return "%s(%s)" % (name, ", ".join(args))
            p("    t = r.next()")
            p("    k = t[0]")
            p("    if k == \"s\":")
            p("        return %s" % build("_unescape(t[1:])"))
            p("    if k == \"i\":")
            p("        return %s" % build("int(t[1:])"))
            p("    if k == \"f\":")
            p("        return %s" % build("float(t[1:])"))
            p("    if k == \"T\":")
            p("        return %s" % build("True"))
            p("    if k == \"F\":")
            p("        return %s" % build("False"))
            p("    if k == \"-\":")
            p("        return %s" % build("None"))
            p("    if k == \"b\":")
            p("        return %s" % build("bytes([int(x) for x in t[1:].split(\",\")]) if len(t) > 1 else b\"\""))
            p("    if k == \"E\":")
            p("        return %s" % build("_ELLIPSIS"))
            p("    if k == \"I\":")
            p("        raise SyntaxError(\"pyc: the integer constant \" + t[1:] + \" does not fit in 64 bits\")")
            p("    raise SyntaxError(\"pyc: complex constants are not supported (\" + t[1:] + \")\")")
        else:
            args = [read_field(name, t, q, n) for t, q, n in s]
            if kw:
                args.append(kw)
            p("    return %s(%s)" % (name, ", ".join(args)))
        p("")
        p("")

    # One reader per ASDL type, dispatching on the header's class name.
    opt_items = {t for c in concrete for t, q, n in sig[c] if (c.__name__, n) in OPTIONAL_ITEMS}
    for t in sorted(used):
        # _read_T never returns None; _read_opt_T, for a `T?` field, may.
        p("def _dispatch_%s(r, line):" % t)
        p("    h = line.split(\" \")")
        p("    k = h[0]")
        for c in members[t]:
            p("    if k == %r:" % c.__name__)
            p("        return _read_node_%s(r, h)" % c.__name__)
        p("    raise SyntaxError(\"pyc: unexpected %s node \" + k)" % t)
        p("")
        p("")
        p("def _read_%s(r):" % t)
        p("    return _dispatch_%s(r, r.next())" % t)
        p("")
        p("")
        p("def _read_opt_%s(r):" % t)
        p("    line = r.next()")
        p("    if line == \"-\":")
        p("        return None")
        p("    return _dispatch_%s(r, line)" % t)
        p("")
        p("")
        p("def _read_list_%s(r):" % t)
        p("    t = r.next()")
        p("    out = []")
        p("    for i in range(int(t[1:])):")
        p("        out.append(_read_%s(r))" % t)
        p("    return out")
        p("")
        p("")
        if t in opt_items:
            p("def _read_list_opt_%s(r):" % t)
            p("    t = r.next()")
            p("    out = []")
            p("    for i in range(int(t[1:])):")
            p("        out.append(_read_opt_%s(r))" % t)
            p("    return out")
            p("")
            p("")

    p(dumper_def(concrete))
    p(UNPARSER_DEF)
    p(LIB)
    sys.stdout.write("\n".join(w).rstrip("\n") + "\n")


# The CPython side, run by ast.parse as `python3 -I -c _DUMPER file name`.
DUMPER = r'''
import ast, sys
class Unsupported(Exception):
    def __init__(self, node, what):
        self.node = node
        self.what = what
def esc(s):
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")
def main():
    out = ["PYCAST %d.%d" % sys.version_info[:2]]
    w = out.append
    def emit(v):
        if v is None:
            w("-")
        elif isinstance(v, ast.AST):
            name = type(v).__name__
            fs = _FIELDS.get(name)
            if fs is None:
                raise Unsupported(v, name)
            for f in v._fields:
                if f not in fs and getattr(v, f, None) not in (None, []):
                    raise Unsupported(v, name + "." + f)
            if v._attributes:
                xs = [getattr(v, a, None) for a in v._attributes]
                w(name + " " + " ".join("-1" if x is None else str(x) for x in xs))
            else:
                w(name)
            for f in fs:
                emit(getattr(v, f, None))
        elif isinstance(v, list):
            w("[%d" % len(v))
            for x in v:
                emit(x)
        elif isinstance(v, bool):
            w("T" if v else "F")
        elif isinstance(v, int):
            w(("i%d" if -2**63 <= v < 2**63 else "I%d") % v)
        elif isinstance(v, float):
            w("f" + repr(v))
        elif isinstance(v, str):
            w("s" + esc(v))
        elif isinstance(v, bytes):
            w("b" + ",".join(str(x) for x in v))
        elif v is Ellipsis:
            w("E")
        elif isinstance(v, complex):
            w("c" + repr(v))
        else:
            raise TypeError("unexpected value in the tree: %r" % (v,))
    src = open(sys.argv[1], encoding="utf-8").read()
    def error(lineno, offset, end_lineno, end_offset, msg, text):
        del out[1:]
        w("!")
        for x in (lineno, offset, end_lineno, end_offset):
            w("-" if x is None else "i%d" % x)
        for x in (msg, text):
            w("-" if x is None else "s" + esc(x))
    try:
        tree = ast.parse(src, sys.argv[2])
    except SyntaxError as e:
        error(e.lineno, e.offset, e.end_lineno, e.end_offset, e.msg, e.text)
    else:
        try:
            emit(tree)
        except Unsupported as u:
            n = u.node
            ln = getattr(n, "lineno", None)
            lines = src.splitlines()
            error(ln, None if getattr(n, "col_offset", None) is None else n.col_offset + 1,
                  getattr(n, "end_lineno", None),
                  None if getattr(n, "end_col_offset", None) is None else n.end_col_offset + 1,
                  "pyc's ast module is CPython " + _TARGET + "'s and has no " + u.what +
                  " (Python %d.%d syntax)" % sys.version_info[:2],
                  lines[ln - 1] + "\n" if ln and ln <= len(lines) else None)
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8", "surrogatepass"))
main()
'''



def dumper_def(concrete):
    # The field table goes in front of the dumper's code, so the dumper
    # running under a newer CPython writes 3.12's fields and nothing else.
    fields = "{" + ", ".join("%r: %r" % (c.__name__, tuple(c._fields)) for c in concrete) + "}"
    src = "_TARGET = %r\n_FIELDS = %s\n" % (VERSION, fields) + DUMPER
    return "_DUMPER = %r\n\n" % src

# ast.unparse: CPython rebuilds the tree from its ast.dump text (which every
# node's `_dump` writes) and unparses it, so the output is CPython's by
# construction. `Ellipsis` is ast's deprecated alias class in that namespace
# and must be the constant again; `inf` is how a dump writes an overflowing
# float literal (`1e999`). The dump carries no positions, which unparse reads
# only to look up type-ignore comments, and ast.parse never makes those.
UNPARSER = r'''
import ast, sys
ns = dict(vars(ast))
ns["Ellipsis"] = ...
ns["inf"] = float("inf")
tree = ast.fix_missing_locations(eval(open(sys.argv[1], encoding="utf-8").read(), ns))
sys.stdout.buffer.write(ast.unparse(tree).encode("utf-8", "surrogatepass"))
'''

UNPARSER_DEF = "_UNPARSER = %r\n\n" % UNPARSER

LIB = r'''
def _version_at_least(v, want):
    a = v.split(".")
    b = want.split(".")
    if len(a) != 2 or len(b) != 2 or not a[0].isdigit() or not a[1].isdigit():
        return False
    return int(a[0]) == int(b[0]) and int(a[1]) >= int(b[1])


def _version_ok(head):
    return head[:7] == "PYCAST " and _version_at_least(head[7:], PYCAST_VERSION)


def parse(source, filename="<unknown>", mode="exec"):
    if mode != "exec":
        raise ValueError("pyc's ast.parse supports mode='exec' only")
    path = "/tmp/pyc_ast_" + str(os.getpid()) + ".py"
    f = open(path, "w")
    f.write(source)
    f.close()
    try:
        text = subprocess.check_output(["python3", "-I", "-c", _DUMPER, path, filename], encoding="utf-8")
    finally:
        os.remove(path)
    r = _Reader(text)
    head = r.next()
    if not _version_ok(head):
        raise SyntaxError("pyc's ast module needs CPython " + PYCAST_VERSION +
                          " or later to parse, but python3 is " + head[7:])
    line = r.next()
    if line == "!":
        lineno = _read_opt_int(r)
        offset = _read_opt_int(r)
        end_lineno = _read_opt_int(r)
        end_offset = _read_opt_int(r)
        msg = _read_str(r)
        src_line = _read_str(r)
        raise SyntaxError("" if msg is None else msg, (filename, lineno, offset, src_line, end_lineno, end_offset))
    h = line.split(" ")
    if h[0] != "Module":
        raise SyntaxError("pyc: expected a Module, got " + h[0])
    return _read_node_Module(r, h)


def dump(node):
    return node._dump()


def unparse(node):
    path = "/tmp/pyc_ast_" + str(os.getpid()) + ".dump"
    f = open(path, "w")
    f.write(node._dump())
    f.close()
    try:
        text = subprocess.check_output(["python3", "-I", "-c", _UNPARSER, path], encoding="utf-8")
    finally:
        os.remove(path)
    return text


def iter_child_nodes(node):
    return node._children()


def walk(node):
    todo = [node]
    i = 0
    while i < len(todo):
        n = todo[i]
        i += 1
        for c in n._children():
            todo.append(c)
        yield n


class NodeVisitor(object):
    def visit(self, node):
        # CPython: getattr(self, method, self.generic_visit)(node). The same
        # for methods (never falsy), in the shape issues/219 compiles.
        method = "visit_" + node.__class__.__name__
        visitor = getattr(self, method, None)
        if visitor:
            return visitor(node)
        return self.generic_visit(node)

    def generic_visit(self, node):
        for child in node._children():
            self.visit(child)


def _cleandoc(doc):
    # inspect.cleandoc, CPython 3.12
    lines = doc.expandtabs().split("\n")
    margin = 9223372036854775807
    for line in lines[1:]:
        content = len(line.lstrip())
        if content:
            indent = len(line) - content
            if indent < margin:
                margin = indent
    if lines:
        lines[0] = lines[0].lstrip()
    if margin < 9223372036854775807:
        for i in range(1, len(lines)):
            lines[i] = lines[i][margin:]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return "\n".join(lines)


def get_docstring(node, clean=True):
    if not isinstance(node, (AsyncFunctionDef, FunctionDef, ClassDef, Module)):
        raise TypeError("%r can't have docstrings" % node.__class__.__name__)
    if not (node.body and isinstance(node.body[0], Expr)):
        return None
    text = node.body[0].value._docstring()
    if text is None:
        return None
    if clean:
        text = _cleandoc(text)
    return text
'''

if __name__ == "__main__":
    main()
