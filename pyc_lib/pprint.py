# pprint (issues/207): pprint, pp, pformat, saferepr, isreadable,
# isrecursive and PrettyPrinter, a port of CPython 3.12's module.
#
# CPython picks the layout from the object's __repr__. Here it is picked from
# the object's class, which is known where the call is compiled, so each value
# is laid out in its own type, a mixed tuple's elements included
# (tuple.__pyc_map__, python_ifa_main.cc). A dataclass with the generated
# __repr__ hands over its fields through a method the dataclass lowering
# adds when the program imports this module (python_ifa_dataclass.cc).
#
# Differences from CPython:
#  - dict keys and set elements are sorted with `<`. CPython orders those that
#    have none by the type's name and the address, which changes from run to
#    run; here sorting them raises TypeError, and sort_dicts=False prints them.
#  - the text is written to the stream by one write() call.
#  - a defaultdict is refused, as its repr() is (it prints its factory).
import sys
from collections import Counter, OrderedDict, ChainMap, deque, defaultdict


# len() counts bytes of a str, which is UTF-8 here; a width is in characters.
def _chars(s):
    if s.isascii():
        return len(s)
    n = 0
    for b in s.encode():
        if b & 0xC0 != 0x80:
            n += 1
    return n


def _ordered(keys):
    if len(keys) < 2:
        return keys
    if not hasattr(keys[0], "__lt__"):
        raise TypeError("pyc: pprint cannot sort keys whose class has no __lt__; pass sort_dicts=False")
    return sorted(keys)


# Whether the object prints as dict.__repr__ does: a dict, or an instance of a
# subclass that keeps that __repr__. CPython compares the methods; here a
# subclass is asked by what it prints.
def _is_dict(object):
    if type(object) is dict:
        return True
    if isinstance(object, (Counter, OrderedDict, defaultdict)):
        return False
    if isinstance(object, dict):
        return repr(object) == dict.__repr__(object)
    return False


def _recursion(object):
    return "<Recursion on %s with id=%s>" % (type(object).__name__, id(object))


# re.findall(r'\S*\s*', line), without the empty last match.
def _words(line):
    parts = []
    n = len(line)
    i = 0
    while i < n:
        start = i
        while i < n and not line[i].isspace():
            i += 1
        while i < n and line[i].isspace():
            i += 1
        parts.append(line[start:i])
    return parts


def _wrap_bytes_repr(object, width, allowance):
    chunks = []
    current = b""
    last = len(object) // 4 * 4
    for i in range(0, len(object), 4):
        part = object[i:i + 4]
        candidate = current + part
        if i == last:
            width -= allowance
        if len(repr(candidate)) > width:
            if current:
                chunks.append(repr(current))
            current = part
        else:
            current = candidate
    if current:
        chunks.append(repr(current))
    return chunks


# The loop body of CPython's _format_items: called with each element, in the
# element's own type.
class _Items:
    def __init__(self, printer, n, out, indent, allowance, context, level):
        self.printer = printer
        self.left = n
        self.out = out
        self.indent = indent + printer._indent_per_level
        self.allowance = allowance
        self.context = context
        self.level = level
        if printer._indent_per_level > 1:
            out.append((printer._indent_per_level - 1) * " ")
        self.delimnl = ",\n" + " " * self.indent
        self.delim = ""
        self.max_width = printer._width - self.indent + 1
        self.width = self.max_width

    def __call__(self, ent):
        p = self.printer
        self.left -= 1
        last = self.left == 0
        if last:
            self.max_width -= self.allowance
            self.width -= self.allowance
        if p._compact:
            rep = p._repr(ent, self.context, self.level)
            w = _chars(rep) + 2
            if self.width < w:
                self.width = self.max_width
                if self.delim:
                    self.delim = self.delimnl
            if self.width >= w:
                self.width -= w
                self.out.append(self.delim)
                self.delim = ", "
                self.out.append(rep)
                return 0
        self.out.append(self.delim)
        self.delim = self.delimnl
        p._format(ent, self.out, self.indent, self.allowance if last else 1, self.context, self.level)
        return 0


# The loop body of _format_namespace_items: called with each field.
class _Fields:
    def __init__(self, printer, n, out, indent, allowance, context, level):
        self.printer = printer
        self.left = n
        self.out = out
        self.indent = indent
        self.allowance = allowance
        self.context = context
        self.level = level

    def __call__(self, name, ent):
        self.left -= 1
        last = self.left == 0
        self.out.append(name + "=")
        if not (ent is None or isinstance(ent, (bool, int, float))) and id(ent) in self.context:
            self.out.append("...")
        else:
            self.printer._format(ent, self.out, self.indent + len(name) + 1,
                                 self.allowance if last else 1, self.context, self.level)
        if not last:
            self.out.append(",\n" + " " * self.indent)


# The loop body of _safe_repr for a list or a tuple.
class _Reprs:
    def __init__(self, printer, context, maxlevels, level):
        self.printer = printer
        self.context = context
        self.maxlevels = maxlevels
        self.level = level
        self.parts = []
        self.readable = True
        self.recursive = False

    def __call__(self, ent):
        rep, readable, recursive = self.printer.format(ent, self.context, self.maxlevels, self.level)
        self.parts.append(rep)
        if not readable:
            self.readable = False
        if recursive:
            self.recursive = True
        return 0


class PrettyPrinter:
    def __init__(self, indent=1, width=80, depth=None, stream=None, *,
                 compact=False, sort_dicts=True, underscore_numbers=False):
        indent = int(indent)
        width = int(width)
        if indent < 0:
            raise ValueError("indent must be >= 0")
        if depth is not None and depth <= 0:
            raise ValueError("depth must be > 0")
        if not width:
            raise ValueError("width must be != 0")
        self._depth = 0 if depth is None else depth  # 0: no limit
        self._indent_per_level = indent
        self._width = width
        self._stream = sys.stdout if stream is None else stream
        self._compact = bool(compact)
        self._sort_dicts = bool(sort_dicts)
        self._underscore_numbers = bool(underscore_numbers)

    def pprint(self, object):
        self._stream.write(self.pformat(object) + "\n")

    def pformat(self, object):
        out = []
        self._format(object, out, 0, 0, {}, 0)
        return "".join(out)

    def isrecursive(self, object):
        return self.format(object, {}, 0, 0)[2]

    def isreadable(self, object):
        s, readable, recursive = self.format(object, {}, 0, 0)
        return readable and not recursive

    def format(self, object, context, maxlevels, level):
        return self._safe_repr(object, context, maxlevels, level)

    def _repr(self, object, context, level):
        return self.format(object, context.copy(), self._depth, level)[0]

    def _format(self, object, out, indent, allowance, context, level):
        # A scalar has one form, and its id() is its value here, not an address.
        if object is None:
            out.append(self._repr(None, context, level))
            return
        if isinstance(object, (bool, int, float)):
            out.append(self._repr(object, context, level))
            return
        objid = id(object)
        if objid in context:
            out.append(_recursion(object))
            return
        rep = self._repr(object, context, level)
        if _chars(rep) <= self._width - indent - allowance:
            out.append(rep)
            return
        context[objid] = 1
        self._layout(object, rep, out, indent, allowance, context, level + 1)
        del context[objid]

    # CPython's _dispatch table. `rep` is the one-line form, for a value
    # that has no other.
    def _layout(self, object, rep, out, indent, allowance, context, level):
        if type(object) is str:
            self._pprint_str(object, out, indent, allowance, level)
        elif type(object) is bytes:
            self._pprint_bytes(object, out, indent, allowance, level)
        elif type(object) is bytearray:
            out.append("bytearray(")
            self._pprint_bytes(bytes(object), out, indent + 10, allowance + 1, level + 1)
            out.append(")")
        elif type(object) is list:
            out.append("[")
            self._format_items(object, out, indent, allowance + 1, context, level)
            out.append("]")
        elif type(object) is tuple:
            n = len(object)
            endchar = ",)" if n == 1 else ")"
            out.append("(")
            object.__pyc_map__(_Items(self, n, out, indent, allowance + len(endchar), context, level))
            out.append(endchar)
        elif type(object) is set:
            self._pprint_set(object, "{", "}", 0, out, indent, allowance, context, level)
        elif type(object) is frozenset:
            self._pprint_set(object, "frozenset({", "})", 10, out, indent, allowance, context, level)
        elif isinstance(object, OrderedDict):
            name = type(object).__name__
            if not len(object):
                out.append(repr(object))
                return
            out.append(name + "(")
            self._format(list(object.items()), out, indent + len(name) + 1, allowance + 1, context, level)
            out.append(")")
        elif isinstance(object, Counter):
            self._pprint_counter(object, out, indent, allowance, context, level)
        elif _is_dict(object):
            self._pprint_dict(object, out, indent, allowance, context, level)
        elif isinstance(object, deque):
            self._pprint_deque(object, out, indent, allowance, context, level)
        elif isinstance(object, ChainMap):
            self._pprint_chain_map(object, out, indent, allowance, context, level)
        elif hasattr(object, "__pyc_dc_pprint__"):
            n = object.__pyc_dc_pprint_n__()
            if n < 0:  # it has a __repr__ of its own
                out.append(rep)
                return
            name = type(object).__name__
            indent += len(name) + 1
            out.append(name + "(")
            object.__pyc_dc_pprint__(_Fields(self, n, out, indent, allowance, context, level))
            out.append(")")
        else:
            out.append(rep)

    def _pprint_dict(self, object, out, indent, allowance, context, level):
        out.append("{")
        if self._indent_per_level > 1:
            out.append((self._indent_per_level - 1) * " ")
        if len(object):
            keys = list(object.keys())
            if self._sort_dicts:
                keys = _ordered(keys)
            self._format_dict_items(object, keys, out, indent, allowance + 1, context, level)
        out.append("}")

    def _pprint_counter(self, object, out, indent, allowance, context, level):
        if not len(object):
            out.append(repr(object))
            return
        name = type(object).__name__
        out.append(name + "({")
        if self._indent_per_level > 1:
            out.append((self._indent_per_level - 1) * " ")
        keys = [kv[0] for kv in object.most_common()]
        self._format_dict_items(object, keys, out, indent + len(name) + 1, allowance + 2, context, level)
        out.append("})")

    def _format_dict_items(self, object, keys, out, indent, allowance, context, level):
        indent += self._indent_per_level
        delimnl = ",\n" + " " * indent
        last_index = len(keys) - 1
        i = 0
        for key in keys:
            rep = self._repr(key, context, level)
            out.append(rep + ": ")
            self._format(object[key], out, indent + _chars(rep) + 2,
                         allowance if i == last_index else 1, context, level)
            if i != last_index:
                out.append(delimnl)
            i += 1

    def _format_items(self, items, out, indent, allowance, context, level):
        each = _Items(self, len(items), out, indent, allowance, context, level)
        for ent in items:
            each(ent)

    def _pprint_set(self, object, begin, end, more, out, indent, allowance, context, level):
        if not len(object):
            out.append(repr(object))
            return
        out.append(begin)
        self._format_items(_ordered(list(object)), out, indent + more, allowance + len(end), context, level)
        out.append(end)

    def _pprint_deque(self, object, out, indent, allowance, context, level):
        if not len(object):
            out.append(repr(object))
            return
        name = type(object).__name__
        indent += len(name) + 1
        out.append(name + "([")
        if object.maxlen is None:
            self._format_items(object, out, indent, allowance + 2, context, level)
            out.append("])")
        else:
            self._format_items(object, out, indent, 2, context, level)
            out.append("],\n" + " " * indent + "maxlen=" + self._repr(object.maxlen, context, level) + ")")

    def _pprint_chain_map(self, object, out, indent, allowance, context, level):
        name = type(object).__name__
        indent += len(name) + 1
        out.append(name + "(")
        n = len(object.maps)
        i = 0
        for m in object.maps:
            i += 1
            if i == n:
                self._format(m, out, indent, allowance + 1, context, level)
                out.append(")")
            else:
                self._format(m, out, indent, 1, context, level)
                out.append(",\n" + " " * indent)

    def _pprint_str(self, object, out, indent, allowance, level):
        if not len(object):
            out.append(repr(object))
            return
        chunks = []
        lines = object.splitlines(True)
        if level == 1:
            indent += 1
            allowance += 1
        max_width1 = max_width = self._width - indent
        rep = ""
        for i, line in enumerate(lines):
            rep = repr(line)
            if i == len(lines) - 1:
                max_width1 -= allowance
            if _chars(rep) <= max_width1:
                chunks.append(rep)
            else:
                parts = _words(line)
                max_width2 = max_width
                current = ""
                for j, part in enumerate(parts):
                    candidate = current + part
                    if j == len(parts) - 1 and i == len(lines) - 1:
                        max_width2 -= allowance
                    if _chars(repr(candidate)) > max_width2:
                        if current:
                            chunks.append(repr(current))
                        current = part
                    else:
                        current = candidate
                if current:
                    chunks.append(repr(current))
        if len(chunks) == 1:
            out.append(rep)
            return
        if level == 1:
            out.append("(")
        out.append(("\n" + " " * indent).join(chunks))
        if level == 1:
            out.append(")")

    def _pprint_bytes(self, object, out, indent, allowance, level):
        if len(object) <= 4:
            out.append(repr(object))
            return
        parens = level == 1
        if parens:
            indent += 1
            allowance += 1
            out.append("(")
        out.append(("\n" + " " * indent).join(_wrap_bytes_repr(object, self._width - indent, allowance)))
        if parens:
            out.append(")")

    # (repr, isreadable, isrecursive)
    def _safe_repr(self, object, context, maxlevels, level):
        if object is None:
            return "None", True, False
        if type(object) is int:
            if self._underscore_numbers:
                return f"{object:_d}", True, False
            return repr(object), True, False
        if isinstance(object, (str, bytes, bytearray, float, bool)):
            return repr(object), True, False
        if _is_dict(object):
            return self._repr_dict(object, context, maxlevels, level)
        if type(object) is list:
            if not len(object):
                return "[]", True, False
            if maxlevels and level >= maxlevels:
                return "[...]", False, id(object) in context
            if id(object) in context:
                return _recursion(object), False, True
            context[id(object)] = 1
            each = _Reprs(self, context, maxlevels, level + 1)
            for ent in object:
                each(ent)
            del context[id(object)]
            return "[" + ", ".join(each.parts) + "]", each.readable, each.recursive
        if type(object) is tuple:
            n = len(object)
            if n == 0:
                return "()", True, False
            end = ",)" if n == 1 else ")"
            if maxlevels and level >= maxlevels:
                return "(..." + end, False, id(object) in context
            if id(object) in context:
                return _recursion(object), False, True
            context[id(object)] = 1
            each = _Reprs(self, context, maxlevels, level + 1)
            object.__pyc_map__(each)
            del context[id(object)]
            return "(" + ", ".join(each.parts) + end, each.readable, each.recursive
        rep = repr(object)
        return rep, rep != "" and not rep.startswith("<"), False

    def _repr_dict(self, object, context, maxlevels, level):
        if not len(object):
            return "{}", True, False
        if maxlevels and level >= maxlevels:
            return "{...}", False, id(object) in context
        if id(object) in context:
            return _recursion(object), False, True
        context[id(object)] = 1
        keys = list(object.keys())
        if self._sort_dicts:
            keys = _ordered(keys)
        parts = []
        readable = True
        recursive = False
        for k in keys:
            krepr, kreadable, krecur = self.format(k, context, maxlevels, level + 1)
            vrepr, vreadable, vrecur = self.format(object[k], context, maxlevels, level + 1)
            parts.append(krepr + ": " + vrepr)
            readable = readable and kreadable and vreadable
            if krecur or vrecur:
                recursive = True
        del context[id(object)]
        return "{" + ", ".join(parts) + "}", readable, recursive


def pprint(object, stream=None, indent=1, width=80, depth=None, *,
           compact=False, sort_dicts=True, underscore_numbers=False):
    PrettyPrinter(stream=stream, indent=indent, width=width, depth=depth, compact=compact,
                  sort_dicts=sort_dicts, underscore_numbers=underscore_numbers).pprint(object)


def pformat(object, indent=1, width=80, depth=None, *,
            compact=False, sort_dicts=True, underscore_numbers=False):
    return PrettyPrinter(indent=indent, width=width, depth=depth, compact=compact,
                         sort_dicts=sort_dicts, underscore_numbers=underscore_numbers).pformat(object)


def pp(object, stream=None, indent=1, width=80, depth=None, *,
       compact=False, sort_dicts=False, underscore_numbers=False):
    pprint(object, stream, indent, width, depth, compact=compact, sort_dicts=sort_dicts,
           underscore_numbers=underscore_numbers)


def saferepr(object):
    return PrettyPrinter()._safe_repr(object, {}, 0, 0)[0]


def isreadable(object):
    return PrettyPrinter()._safe_repr(object, {}, 0, 0)[1]


def isrecursive(object):
    return PrettyPrinter()._safe_repr(object, {}, 0, 0)[2]
