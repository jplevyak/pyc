# pyc shim for the standard `csv` module: CPython 3.12's reader and writer
# (the state machines of Modules/_csv.c), dialects, DictReader and
# DictWriter (issues/207).
#
# Not provided, each a compile error or a raise:
#  - Sniffer;
#  - a reader with QUOTE_NONNUMERIC, whose rows mix str and float;
#  - a DictReader row longer than the fieldnames, which CPython stores as a
#    list among the str values.
#
# A row that mixes types is written from a tuple, `w.writerow(("a", 1))`:
# a list holds one element type in pyc.

QUOTE_MINIMAL = 0
QUOTE_ALL = 1
QUOTE_NONNUMERIC = 2
QUOTE_NONE = 3
QUOTE_STRINGS = 4
QUOTE_NOTNULL = 5

__version__ = "1.0"


class Error(Exception):
    pass


class Dialect:
    delimiter = None
    quotechar = None
    escapechar = None
    doublequote = True
    skipinitialspace = False
    lineterminator = None
    quoting = QUOTE_MINIMAL
    strict = False


class excel(Dialect):
    delimiter = ","
    quotechar = '"'
    doublequote = True
    skipinitialspace = False
    lineterminator = "\r\n"
    quoting = QUOTE_MINIMAL


class excel_tab(excel):
    delimiter = "\t"


class unix_dialect(Dialect):
    delimiter = ","
    quotechar = '"'
    doublequote = True
    skipinitialspace = False
    lineterminator = "\n"
    quoting = QUOTE_ALL


# A parameter that was not passed, where None means something. No
# 1-character setting can equal it.
_UNSET = "<unset>"


# _csv.Dialect: the checked settings. An unset quotechar or escapechar is ""
# inside, which no character equals, and None to the program.
class _Dialect:
    def __init__(self, delimiter, quotechar, escapechar, doublequote, skipinitialspace,
                 lineterminator, quoting, strict):
        self.delimiter = delimiter
        self._quote = quotechar
        self._escape = escapechar
        self.doublequote = doublequote
        self.skipinitialspace = skipinitialspace
        self.lineterminator = lineterminator
        self.quoting = quoting
        self.strict = strict

    @property
    def quotechar(self):
        return None if self._quote == "" else self._quote

    @property
    def escapechar(self):
        return None if self._escape == "" else self._escape


def _char(name, v):
    if v is None:
        return ""
    if len(v) != 1:
        raise TypeError('"' + name + '" must be a 1-character string')
    return v


def _build(d, delimiter, doublequote, escapechar, lineterminator, quotechar, quoting,
           skipinitialspace, strict):
    dl = d.delimiter if delimiter is None else delimiter
    if dl is None:
        raise TypeError('"delimiter" must be string, not NoneType')
    if len(dl) != 1:
        raise TypeError('"delimiter" must be a 1-character string')
    if escapechar == _UNSET:
        es = _char("escapechar", d.escapechar)
    else:
        es = _char("escapechar", escapechar)
    if quotechar == _UNSET:
        qu = _char("quotechar", d.quotechar)
    else:
        qu = _char("quotechar", quotechar)
    qg = d.quoting if quoting is None else quoting
    if qg < 0 or qg > 5:
        raise TypeError('bad "quoting" value')
    if qg != QUOTE_NONE and qu == "":
        raise TypeError("quotechar must be set if quoting enabled")
    lt = d.lineterminator if lineterminator is None else lineterminator
    if lt is None:
        raise TypeError("lineterminator must be set")
    return _Dialect(dl, qu, es,
                    d.doublequote if doublequote is None else bool(doublequote),
                    d.skipinitialspace if skipinitialspace is None else bool(skipinitialspace),
                    lt, qg,
                    d.strict if strict is None else bool(strict))


def _resolve(dialect, delimiter, doublequote, escapechar, lineterminator, quotechar, quoting,
             skipinitialspace, strict):
    if dialect is None:
        # With no dialect, quotechar=None alone means no quoting.
        if quotechar is None and quoting is None:
            quoting = QUOTE_NONE
        return _build(_dialects["excel"], delimiter, doublequote, escapechar, lineterminator,
                      quotechar, quoting, skipinitialspace, strict)
    if isinstance(dialect, str):
        return _build(get_dialect(dialect), delimiter, doublequote, escapechar, lineterminator,
                      quotechar, quoting, skipinitialspace, strict)
    return _build(dialect, delimiter, doublequote, escapechar, lineterminator, quotechar, quoting,
                  skipinitialspace, strict)


_dialects = {
    "excel": _Dialect(",", '"', "", True, False, "\r\n", QUOTE_MINIMAL, False),
    "excel-tab": _Dialect("\t", '"', "", True, False, "\r\n", QUOTE_MINIMAL, False),
    "unix": _Dialect(",", '"', "", True, False, "\n", QUOTE_ALL, False),
}


def get_dialect(name):
    if name not in _dialects:
        raise Error("unknown dialect")
    return _dialects[name]


def register_dialect(name, dialect=None, delimiter=None, doublequote=None, escapechar=_UNSET,
                     lineterminator=None, quotechar=_UNSET, quoting=None, skipinitialspace=None,
                     strict=None):
    _dialects[name] = _resolve(dialect, delimiter, doublequote, escapechar, lineterminator,
                               quotechar, quoting, skipinitialspace, strict)


def unregister_dialect(name):
    if name not in _dialects:
        raise Error("unknown dialect")
    del _dialects[name]


def list_dialects():
    return list(_dialects)


_field_limit = 128 * 1024


def field_size_limit(new_limit=None):
    global _field_limit
    old = _field_limit
    if new_limit is not None:
        _field_limit = new_limit
    return old


# The reader's states, _csv.c's ParserState. An end of line reaches each
# state as the character "".
_START_RECORD = 0
_START_FIELD = 1
_ESCAPED_CHAR = 2
_IN_FIELD = 3
_IN_QUOTED_FIELD = 4
_ESCAPE_IN_QUOTED_FIELD = 5
_QUOTE_IN_QUOTED_FIELD = 6
_EAT_CRNL = 7
_AFTER_ESCAPED_CRNL = 8


class reader:
    def __init__(self, csvfile, dialect=None, delimiter=None, doublequote=None,
                 escapechar=_UNSET, lineterminator=None, quotechar=_UNSET, quoting=None,
                 skipinitialspace=None, strict=None):
        self.dialect = _resolve(dialect, delimiter, doublequote, escapechar, lineterminator,
                                quotechar, quoting, skipinitialspace, strict)
        if self.dialect.quoting == QUOTE_NONNUMERIC:
            raise NotImplementedError("csv.reader: QUOTE_NONNUMERIC rows mix str and float")
        self.line_num = 0
        self._lines = iter(csvfile)
        self._state = _START_RECORD
        self._fields = [""]
        self._parts = [""]
        self._size = 0
        # The characters that end a run of ordinary ones, unquoted and quoted.
        self._stops = "\r\n" + self.dialect.delimiter + self.dialect._escape
        self._qstops = self.dialect._quote + self.dialect._escape

    def __iter__(self):
        return self

    def _add(self, s):
        self._size += len(s)
        if self._size > _field_limit:
            raise Error("field larger than field limit (" + str(_field_limit) + ")")
        self._parts.append(s)

    def _save(self):
        self._fields.append("".join(self._parts))
        self._parts = [""]
        self._size = 0

    def _line(self, line):
        d = self.dialect
        quote = d._quote
        escape = d._escape
        delimiter = d.delimiter
        quoted = d.quoting != QUOTE_NONE
        stops = self._stops
        qstops = self._qstops
        n = len(line)
        state = self._state
        i = 0
        while i <= n:
            c = line[i] if i < n else ""
            i += 1
            eol = c == "" or c == "\n" or c == "\r"
            ended = _START_RECORD if c == "" else _EAT_CRNL
            if state == _START_RECORD:
                if c == "":
                    continue
                if eol:
                    state = _EAT_CRNL
                    continue
                state = _START_FIELD
            # After an escaped newline, ordinary characters are added without
            # leaving this state, so only a real newline ends the record.
            if state == _AFTER_ESCAPED_CRNL and c == "":
                continue
            if state == _START_FIELD:
                if eol:
                    self._save()
                    state = ended
                elif c == quote and quoted:
                    state = _IN_QUOTED_FIELD
                elif c == escape:
                    state = _ESCAPED_CHAR
                elif c == " " and d.skipinitialspace:
                    pass
                elif c == delimiter:
                    self._save()
                else:
                    j = i
                    while j < n and line[j] not in stops:
                        j += 1
                    self._add(line[i - 1:j])
                    i = j
                    state = _IN_FIELD
            elif state == _IN_FIELD or state == _AFTER_ESCAPED_CRNL:
                if eol:
                    self._save()
                    state = ended
                elif c == escape:
                    state = _ESCAPED_CHAR
                elif c == delimiter:
                    self._save()
                    state = _START_FIELD
                else:
                    j = i
                    while j < n and line[j] not in stops:
                        j += 1
                    self._add(line[i - 1:j])
                    i = j
            elif state == _IN_QUOTED_FIELD:
                if c == "":
                    pass
                elif c == escape:
                    state = _ESCAPE_IN_QUOTED_FIELD
                elif c == quote and quoted:
                    state = _QUOTE_IN_QUOTED_FIELD if d.doublequote else _IN_FIELD
                else:
                    j = i
                    while j < n and line[j] not in qstops:
                        j += 1
                    self._add(line[i - 1:j])
                    i = j
            elif state == _QUOTE_IN_QUOTED_FIELD:
                if quoted and c == quote:
                    self._add(c)
                    state = _IN_QUOTED_FIELD
                elif c == delimiter:
                    self._save()
                    state = _START_FIELD
                elif eol:
                    self._save()
                    state = ended
                elif not d.strict:
                    self._add(c)
                    state = _IN_FIELD
                else:
                    raise Error("'" + delimiter + "' expected after '" + quote + "'")
            elif state == _ESCAPED_CHAR:
                if c == "\n" or c == "\r":
                    self._add(c)
                    state = _AFTER_ESCAPED_CRNL
                else:
                    self._add("\n" if c == "" else c)
                    state = _IN_FIELD
            elif state == _ESCAPE_IN_QUOTED_FIELD:
                self._add("\n" if c == "" else c)
                state = _IN_QUOTED_FIELD
            else:
                if c == "":
                    state = _START_RECORD
                elif not eol:
                    raise Error("new-line character seen in unquoted field - "
                                "do you need to open the file with newline=''?")
        self._state = state

    def __next__(self):
        self._fields = []
        self._parts = [""]
        self._size = 0
        self._state = _START_RECORD
        while True:
            ended = False
            line = ""
            try:
                line = next(self._lines)
            except StopIteration:
                ended = True
            if ended:
                if self._size == 0 and self._state != _IN_QUOTED_FIELD:
                    raise StopIteration
                if self.dialect.strict:
                    raise Error("unexpected end of data")
                self._save()
                break
            self.line_num += 1
            self._line(line)
            if self._state == _START_RECORD:
                break
        return self._fields


# One field to write: its text, and what the quoting rules ask of its type.
_NONE = 0
_STRING = 1
_NUMBER = 2
_OTHER = 3


class _Cell:
    def __init__(self, text, kind):
        self.text = text
        self.kind = kind


def _cell(x):
    if x is None:
        return _Cell("", _NONE)
    if isinstance(x, str):
        return _Cell(x, _STRING)
    if isinstance(x, (int, float, complex)):
        return _Cell(str(x), _NUMBER)
    if hasattr(x, "__float__") or hasattr(x, "__int__") or hasattr(x, "__index__"):
        return _Cell(str(x), _NUMBER)
    return _Cell(str(x), _OTHER)


# A tuple's elements keep their own types through __pyc_map__.
def _cells(row):
    if isinstance(row, tuple):
        return list(row.__pyc_map__(_cell))
    return [_cell(x) for x in row]


class writer:
    def __init__(self, csvfile, dialect=None, delimiter=None, doublequote=None,
                 escapechar=_UNSET, lineterminator=None, quotechar=_UNSET, quoting=None,
                 skipinitialspace=None, strict=None):
        self.dialect = _resolve(dialect, delimiter, doublequote, escapechar, lineterminator,
                                quotechar, quoting, skipinitialspace, strict)
        self._file = csvfile
        d = self.dialect
        self._special = d.delimiter + d._escape + d._quote + "\n\r" + d.lineterminator

    # join_append: one field, escaped, and quoted if it was asked for or a
    # character needs it.
    def _field(self, cell):
        d = self.dialect
        quoting = d.quoting
        text = cell.text
        if quoting == QUOTE_ALL:
            quoted = True
        elif quoting == QUOTE_NONNUMERIC:
            quoted = cell.kind != _NUMBER
        elif quoting == QUOTE_STRINGS:
            quoted = cell.kind == _STRING
        elif quoting == QUOTE_NOTNULL:
            quoted = cell.kind != _NONE
        else:
            quoted = False
        if text == "" and d.delimiter == " " and d.skipinitialspace:
            if quoting == QUOTE_NONE or (cell.kind == _NONE and
                                         (quoting == QUOTE_STRINGS or quoting == QUOTE_NOTNULL)):
                raise Error("empty field must be quoted if delimiter is a space "
                            "and skipinitialspace is true")
            quoted = True
        special = self._special
        plain = True
        for c in text:
            if c in special:
                plain = False
                break
        if not plain:
            out = []
            for c in text:
                if c in special:
                    want_escape = False
                    if quoting == QUOTE_NONE:
                        want_escape = True
                    else:
                        if c == d._quote:
                            if d.doublequote:
                                out.append(c)
                            else:
                                want_escape = True
                        elif c == d._escape:
                            want_escape = True
                        if not want_escape:
                            quoted = True
                    if want_escape:
                        if d._escape == "":
                            raise Error("need to escape, but no escapechar set")
                        out.append(d._escape)
                out.append(c)
            text = "".join(out)
        if quoted:
            return d._quote + text + d._quote
        return text

    def _write_cells(self, cells):
        d = self.dialect
        s = d.delimiter.join([self._field(c) for c in cells])
        if len(cells) > 0 and s == "":
            null_field = cells[-1].kind == _NONE
            if d.quoting == QUOTE_NONE or (null_field and (d.quoting == QUOTE_STRINGS or
                                                           d.quoting == QUOTE_NOTNULL)):
                raise Error("single empty field record must be quoted")
            s = d._quote + d._quote
        return self._file.write(s + d.lineterminator)

    def writerow(self, row):
        return self._write_cells(_cells(row))

    def writerows(self, rows):
        for row in rows:
            self._write_cells(_cells(row))


class DictReader:
    def __init__(self, f, fieldnames=None, restkey=None, restval=None, dialect="excel",
                 delimiter=None, doublequote=None, escapechar=_UNSET, lineterminator=None,
                 quotechar=_UNSET, quoting=None, skipinitialspace=None, strict=None):
        self._fieldnames = None if fieldnames is None else list(fieldnames)
        self.restkey = restkey
        self.restval = restval
        self.reader = reader(f, dialect, delimiter, doublequote, escapechar, lineterminator,
                             quotechar, quoting, skipinitialspace, strict)
        self.dialect = dialect
        self.line_num = 0

    def __iter__(self):
        return self

    @property
    def fieldnames(self):
        if self._fieldnames is None:
            try:
                self._fieldnames = next(self.reader)
            except StopIteration:
                pass
        self.line_num = self.reader.line_num
        return self._fieldnames

    @fieldnames.setter
    def fieldnames(self, value):
        self._fieldnames = value

    def __next__(self):
        if self.line_num == 0:
            self.fieldnames
        row = next(self.reader)
        self.line_num = self.reader.line_num
        while len(row) == 0:
            row = next(self.reader)
        names = self.fieldnames
        lf = len(names)
        lr = len(row)
        if lf < lr:
            raise NotImplementedError("csv.DictReader: a row has more fields than fieldnames")
        d = {}
        for i in range(lf):
            if i < lr:
                d[names[i]] = row[i]
            else:
                d[names[i]] = self.restval
        return d


class DictWriter:
    def __init__(self, f, fieldnames, restval="", extrasaction="raise", dialect="excel",
                 delimiter=None, doublequote=None, escapechar=_UNSET, lineterminator=None,
                 quotechar=_UNSET, quoting=None, skipinitialspace=None, strict=None):
        self.fieldnames = list(fieldnames)
        self.restval = restval
        action = extrasaction.lower()
        if action != "raise" and action != "ignore":
            raise ValueError("extrasaction (" + action + ") must be 'raise' or 'ignore'")
        self.extrasaction = action
        self.writer = writer(f, dialect, delimiter, doublequote, escapechar, lineterminator,
                             quotechar, quoting, skipinitialspace, strict)

    def writeheader(self):
        return self.writer.writerow(self.fieldnames)

    def writerow(self, rowdict):
        if self.extrasaction == "raise":
            wrong = [k for k in rowdict if k not in self.fieldnames]
            if len(wrong) > 0:
                raise ValueError("dict contains fields not in fieldnames: " +
                                 ", ".join([repr(x) for x in wrong]))
        cells = []
        for key in self.fieldnames:
            if key in rowdict:
                cells.append(_cell(rowdict[key]))
            else:
                cells.append(_cell(self.restval))
        return self.writer._write_cells(cells)

    def writerows(self, rowdicts):
        for rowdict in rowdicts:
            self.writerow(rowdict)
