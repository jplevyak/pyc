# The parser behind datetime.strptime and time.strptime (CPython 3.12's
# Lib/_strptime.py), and the calendar arithmetic it shares with datetime.
#
# CPython turns the format into a regular expression. This matches the same
# alternatives in the same order, with the same backtracking, directly. The
# locale is C's, and a directive used twice raises ValueError rather than
# re.error.

def is_leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def days_before_year(year):
    y = year - 1
    return y * 365 + y // 4 - y // 100 + y // 400


def days_in_month(year, month):
    if month == 2 and is_leap(year):
        return 29
    return 30 if month in (4, 6, 9, 11) else (28 if month == 2 else 31)


def days_before_month(year, month):
    # 31-day months, less what the short ones lack.
    n = (month - 1) * 31
    if month > 2:
        n -= (4 * month + 23) // 10
    if month > 2 and is_leap(year):
        n += 1
    return n


def ymd2ord(year, month, day):
    return days_before_year(year) + days_before_month(year, month) + day


def ord2ymd(n):
    n -= 1
    n400 = n // 146097
    n = n % 146097
    year = n400 * 400 + 1
    n100 = n // 36524
    n = n % 36524
    n4 = n // 1461
    n = n % 1461
    n1 = n // 365
    n = n % 365
    year += n100 * 100 + n4 * 4 + n1
    if n1 == 4 or n100 == 4:
        return (year - 1, 12, 31)
    month = (n + 50) >> 5
    preceding = days_before_month(year, month)
    if preceding > n:
        month -= 1
        preceding = days_before_month(year, month)
    return (year, month, n - preceding + 1)


# The ordinal of the Monday that starts ISO week 1 of the year.
def iso_week1_monday(year):
    firstday = ymd2ord(year, 1, 1)
    firstweekday = (firstday + 6) % 7
    monday = firstday - firstweekday
    if firstweekday > 3:
        monday += 7
    return monday


_D = "0123456789"
_N = "123456789"
_SPACES = " \t\n\r\f\v\x1c\x1d\x1e\x1f"


# Each directive's alternatives, in the order of CPython's regular
# expression, as the characters allowed at each position.
def _fields():
    return {
        "d": [["3", "01"], ["12", _D], ["0", _N], [_N], [" ", _N]],
        "f": [[_D, _D, _D, _D, _D, _D], [_D, _D, _D, _D, _D], [_D, _D, _D, _D], [_D, _D, _D], [_D, _D], [_D]],
        "H": [["2", "0123"], ["01", _D], [_D]],
        "I": [["1", "012"], ["0", _N], [_N], [" ", _N]],
        "G": [[_D, _D, _D, _D]],
        "j": [["3", "6", "0123456"], ["3", "012345", _D], ["12", _D, _D], ["0", _N, _D], ["0", "0", _N],
              [_N, _D], ["0", _N], [_N]],
        "m": [["1", "012"], ["0", _N], [_N]],
        "M": [["012345", _D], [_D]],
        "S": [["6", "01"], ["012345", _D], [_D]],
        "U": [["5", "0123"], ["01234", _D], [_D]],
        "W": [["5", "0123"], ["01234", _D], [_D]],
        "w": [["0123456"]],
        "u": [["1234567"]],
        "V": [["5", "0123"], ["0", _N], ["1234", _D], [_D]],
        "y": [[_D, _D]],
        "Y": [[_D, _D, _D, _D]],
    }


def _weekdays():
    return ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _weekdays_by_length():
    return ["wednesday", "thursday", "saturday", "tuesday", "monday", "friday", "sunday"]


def _months():
    return ["january", "february", "march", "april", "may", "june", "july", "august", "september",
           "october", "november", "december"]


def _months_by_length():
    return ["september", "february", "november", "december", "january", "october", "august",
            "march", "april", "june", "july", "may"]


def _abbreviated(names):
    return [n[:3] for n in names]


# One piece of the format: a literal character, a run of white space, or a
# directive.
_LITERAL = 0
_SPACE = 1
_DIRECTIVE = 2


class _Token:
    def __init__(self, kind, text):
        self.kind = kind
        self.text = text


def _add_tokens(format, whole, fields, out):
    i = 0
    n = len(format)
    while i < n:
        c = format[i]
        i += 1
        if c in _SPACES:
            while i < n and format[i] in _SPACES:
                i += 1
            out.append(_Token(_SPACE, " "))
        elif c != "%":
            out.append(_Token(_LITERAL, c.lower()))
        else:
            if i >= n:
                raise ValueError("stray % in format '" + whole + "'")
            d = format[i]
            i += 1
            if d == "O" and i < n:
                d = "O" + format[i]
                i += 1
            if d == "%":
                out.append(_Token(_LITERAL, "%"))
            elif d == "c":
                _add_tokens("%a %b %d %H:%M:%S %Y", whole, fields, out)
            elif d == "x":
                _add_tokens("%m/%d/%y", whole, fields, out)
            elif d == "X":
                _add_tokens("%H:%M:%S", whole, fields, out)
            elif d in fields or d in ("a", "A", "b", "B", "p", "z", "Z") or d in (
                    "Od", "Om", "Oy", "OH", "OI", "OM", "OS", "Ow"):
                name = d[-1:]
                for t in out:
                    if t.kind == _DIRECTIVE and t.text[-1:] == name:
                        raise ValueError("redefinition of group name '" + name + "'")
                out.append(_Token(_DIRECTIVE, d))
            else:
                raise ValueError("'" + d + "' is a bad directive in format '" + whole + "'")


def _field_ends(alternatives, s, i):
    out = []
    n = len(s)
    for a in alternatives:
        k = i
        ok = True
        for chars in a:
            if k < n and s[k] in chars:
                k += 1
            else:
                ok = False
                break
        if ok:
            out.append(k)
    return out


def _name_ends(names, low, i):
    out = []
    for m in names:
        if m != "" and low.startswith(m, i):
            out.append(i + len(m))
    return out


def _digits_at(s, i, count):
    if i + count > len(s):
        return False
    for k in range(i, i + count):
        if s[k] not in _D:
            return False
    return True


# [+-]HH:?MM(:?SS(\.f{1,6})?)? or Z
def _offset_ends(s, i):
    n = len(s)
    out = []
    if i >= n:
        return out
    if s[i] == "Z":
        return [i + 1]
    if s[i] != "+" and s[i] != "-":
        return out
    k = i + 1
    if not _digits_at(s, k, 2):
        return out
    k += 2
    if k < n and s[k] == ":":
        k += 1
    if not _digits_at(s, k, 2) or s[k] > "5":
        return out
    k += 2
    m = k
    if m < n and s[m] == ":":
        m += 1
    if _digits_at(s, m, 2) and s[m] <= "5":
        m += 2
        if m < n and s[m] == ".":
            f = 0
            while f < 6 and _digits_at(s, m + 1 + f, 1):
                f += 1
            while f > 0:
                out.append(m + 1 + f)
                f -= 1
        out.append(m)
    out.append(k)
    return out


class _Matcher:
    def __init__(self, tokens, s, zones, fields):
        self.fields = fields
        self.tokens = tokens
        self.s = s
        self.low = s.lower()
        self.zones = zones
        self.starts = [0] * len(tokens)
        self.ends = [0] * len(tokens)

    def candidates(self, t, i):
        if t.kind == _LITERAL:
            return [i + 1] if i < len(self.s) and self.low[i] == t.text else []
        if t.kind == _SPACE:
            k = i
            while k < len(self.s) and self.s[k] in _SPACES:
                k += 1
            return list(range(k, i, -1))
        d = t.text
        if d == "a":
            return _name_ends(_abbreviated(_weekdays()), self.low, i)
        if d == "A":
            return _name_ends(_weekdays_by_length(), self.low, i)
        if d == "b":
            return _name_ends(_abbreviated(_months()), self.low, i)
        if d == "B":
            return _name_ends(_months_by_length(), self.low, i)
        if d == "p":
            return _name_ends(["am", "pm"], self.low, i)
        if d == "z":
            return _offset_ends(self.s, i)
        if d == "Z":
            return _name_ends(self.zones, self.low, i)
        if d == "Ow":
            return _field_ends([[_D]], self.s, i)
        if len(d) == 2:
            return _field_ends([[_D, _D], [_D], [" ", _D]], self.s, i)
        return _field_ends(self.fields[d], self.s, i)

    # The end of the first match, in the regular expression's order, or -1.
    def match(self, ti, i):
        if ti == len(self.tokens):
            return i
        for e in self.candidates(self.tokens[ti], i):
            r = self.match(ti + 1, e)
            if r >= 0:
                self.starts[ti] = i
                self.ends[ti] = e
                return r
        return -1


class Parsed:
    def __init__(self):
        self.year = 1900
        self.month = 1
        self.day = 1
        self.hour = 0
        self.minute = 0
        self.second = 0
        self.fraction = 0
        self.weekday = -1
        self.julian = -1
        self.isdst = -1
        self.zone = ""
        self.has_offset = False
        self.gmtoff = 0
        self.gmtoff_fraction = 0


def _julian_from_week(year, week, weekday, starts_monday):
    first = (ymd2ord(year, 1, 1) + 6) % 7
    if not starts_monday:
        first = (first + 1) % 7
        weekday = (weekday + 1) % 7
    week_0_length = (7 - first) % 7
    if week == 0:
        return 1 + weekday - first
    return 1 + week_0_length + 7 * (week - 1) + weekday


def _check_date(year, month, day):
    if year < 1 or year > 9999:
        raise ValueError("year " + str(year) + " is out of range")
    if day > days_in_month(year, month):
        raise ValueError("day is out of range for month")


# `std` and `dst` are the local zone's names, as time.tzname has them.
def parse(s, format, std, dst):
    tokens = [_Token(_LITERAL, "")]
    tokens.pop()
    fields = _fields()
    _add_tokens(format, format, fields, tokens)
    std = std.lower()
    dst = dst.lower()
    zones = sorted(["gmt", "utc", std, dst], key=len, reverse=True)
    m = _Matcher(tokens, s, zones, fields)
    end = m.match(0, 0)
    if end < 0:
        raise ValueError("time data " + repr(s) + " does not match format " + repr(format))
    if end != len(s):
        raise ValueError("unconverted data remains: " + s[end:])
    g = {"": ""}
    for i in range(len(tokens)):
        if tokens[i].kind == _DIRECTIVE:
            g[tokens[i].text[-1:]] = s[m.starts[i]:m.ends[i]]
    p = Parsed()
    has_year = False
    iso_year = -1
    iso_week = -1
    week = -1
    starts_monday = False
    weekday = -1
    julian = 0
    has_julian = False
    for key in g:
        v = g[key]
        if key == "y":
            p.year = int(v)
            p.year += 2000 if p.year <= 68 else 1900
            has_year = True
        elif key == "Y":
            p.year = int(v)
            has_year = True
        elif key == "G":
            iso_year = int(v)
        elif key == "m":
            p.month = int(v)
        elif key == "B":
            p.month = _months().index(v.lower()) + 1
        elif key == "b":
            p.month = _abbreviated(_months()).index(v.lower()) + 1
        elif key == "d":
            p.day = int(v)
        elif key == "H":
            p.hour = int(v)
        elif key == "I":
            p.hour = int(v)
            half = g["p"].lower() if "p" in g else ""
            if half == "pm":
                if p.hour != 12:
                    p.hour += 12
            elif p.hour == 12:
                p.hour = 0
        elif key == "M":
            p.minute = int(v)
        elif key == "S":
            p.second = int(v)
        elif key == "f":
            p.fraction = int(v + "0" * (6 - len(v)))
        elif key == "A":
            weekday = _weekdays().index(v.lower())
        elif key == "a":
            weekday = _abbreviated(_weekdays()).index(v.lower())
        elif key == "w":
            weekday = int(v)
            weekday = 6 if weekday == 0 else weekday - 1
        elif key == "u":
            weekday = int(v) - 1
        elif key == "j":
            julian = int(v)
            has_julian = True
        elif key == "U":
            week = int(v)
            starts_monday = False
        elif key == "W":
            week = int(v)
            starts_monday = True
        elif key == "V":
            iso_week = int(v)
        elif key == "z":
            p.has_offset = True
            if v != "Z":
                z = v
                if z[3] == ":":
                    z = z[:3] + z[4:]
                    if len(z) > 5:
                        if z[5] != ":":
                            raise ValueError("Inconsistent use of : in " + v)
                        z = z[:5] + z[6:]
                seconds = int(z[5:7]) if len(z) >= 7 else 0
                p.gmtoff = int(z[1:3]) * 3600 + int(z[3:5]) * 60 + seconds
                rest = z[8:]
                p.gmtoff_fraction = int(rest + "0" * (6 - len(rest)))
                if z[0] == "-":
                    p.gmtoff = -p.gmtoff
                    p.gmtoff_fraction = -p.gmtoff_fraction
        elif key == "Z":
            p.zone = v
            z = v.lower()
            if std == dst or z == "utc" or z == "gmt" or z == std:
                p.isdst = 0
            else:
                p.isdst = 1
    if iso_year >= 0:
        if has_julian:
            raise ValueError("Day of the year directive '%j' is not compatible with ISO year "
                             "directive '%G'. Use '%Y' instead.")
        if iso_week < 0 or weekday < 0:
            raise ValueError("ISO year directive '%G' must be used with the ISO week directive '%V' "
                             "and a weekday directive ('%A', '%a', '%w', or '%u').")
    elif iso_week >= 0:
        if not has_year or weekday < 0:
            raise ValueError("ISO week directive '%V' must be used with the ISO year directive '%G' "
                             "and a weekday directive ('%A', '%a', '%w', or '%u').")
        raise ValueError("ISO week directive '%V' is incompatible with the year directive '%Y'. Use "
                         "the ISO year '%G' instead.")
    leap_year_fix = False
    if not has_year and p.month == 2 and p.day == 29:
        p.year = 1904
        leap_year_fix = True
    if not has_julian and weekday >= 0:
        if week >= 0:
            julian = _julian_from_week(p.year, week, weekday, starts_monday)
            has_julian = True
            if julian <= 0:
                p.year -= 1
                julian += 366 if is_leap(p.year) else 365
        elif iso_year >= 0 and iso_week >= 0:
            if iso_year < 1:
                raise ValueError("Year is out of range: " + str(iso_year))
            monday = iso_week1_monday(iso_year)
            if iso_week < 1 or iso_week > 53 or (
                    iso_week == 53 and monday + 364 >= iso_week1_monday(iso_year + 1)):
                raise ValueError("Invalid week: " + str(iso_week))
            iso = ord2ymd(monday + (iso_week - 1) * 7 + weekday)
            p.year = iso[0]
            p.month = iso[1]
            p.day = iso[2]
    if not has_julian:
        _check_date(p.year, p.month, p.day)
        julian = ymd2ord(p.year, p.month, p.day) - ymd2ord(p.year, 1, 1) + 1
    else:
        _check_date(p.year, 1, 1)
        found = ord2ymd(julian - 1 + ymd2ord(p.year, 1, 1))
        p.year = found[0]
        p.month = found[1]
        p.day = found[2]
    if weekday < 0:
        weekday = (ymd2ord(p.year, p.month, p.day) + 6) % 7
    p.weekday = weekday
    p.julian = julian
    if leap_year_fix:
        p.year = 1900
    return p
