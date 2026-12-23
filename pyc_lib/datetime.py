# pyc shim for the standard `datetime` module: CPython 3.12's timedelta,
# date, time, datetime, tzinfo and timezone (issues/207). The arithmetic is
# Modules/_datetimemodule.c's and Lib/_pydatetime.py's, with their error
# messages.
#
# Differences from CPython:
#  - the attributes (`d.year`) are plain fields: storing one, which CPython
#    refuses, is not detected;
#  - `timezone(timedelta(0))` equals timezone.utc and prints like it but is
#    not the same object;
#  - a timedelta's division, modulo and float multiplication need its value
#    to fit in 64 bits of microseconds (292,000 years) and raise
#    OverflowError beyond that;
#  - utcnow() and utcfromtimestamp() do not issue their DeprecationWarning;
#  - no pickling.
import math as _math
import time as _time
from collections import namedtuple
import _strptime

MINYEAR = 1
MAXYEAR = 9999
_MAXORDINAL = 3652059

_US_PER_SECOND = 1000000
_US_PER_DAY = 86400000000
_MAX_DELTA_DAYS = 999999999

_MONTHNAMES = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_DAYNAMES = ["", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _pad(n, width):
    s = str(n)
    return "0" * (width - len(s)) + s


def _type_name(x):
    if isinstance(x, datetime):
        return "datetime.datetime"
    if isinstance(x, date):
        return "datetime.date"
    if isinstance(x, time):
        return "datetime.time"
    if isinstance(x, timedelta):
        return "datetime.timedelta"
    return type(x).__name__


def _unsupported(op, a, b):
    return ("unsupported operand type(s) for " + op + ": '" + _type_name(a) + "' and '" +
            _type_name(b) + "'")


def _unordered(op, a, b):
    return ("'" + op + "' not supported between instances of '" + _type_name(a) + "' and '" +
            _type_name(b) + "'")


# (days, microseconds, fraction of a microsecond) of `v` units, where `per_day`
# of them make a day and one is `us` microseconds.
def _split(v, per_day, us):
    if isinstance(v, float):
        if v != v:
            raise ValueError("cannot convert float NaN to integer")
        if v - v != 0.0:
            raise OverflowError("cannot convert float infinity to integer")
        if v > 1e18 or v < -1e18:
            raise OverflowError("Python int too large to convert to C int")
        whole = int(v)
        x = (v - whole) * us
        y = int(x)
        return (whole // per_day, whole % per_day * us + y, x - y)
    return (v // per_day, v % per_day * us, 0.0)


# a / b, correctly rounded as CPython's int division is: beyond 2**53 the
# operands are not exact as floats.
def _true_divide(a, b):
    if -9007199254740992 <= a <= 9007199254740992 and -9007199254740992 <= b <= 9007199254740992:
        return a / b
    negative = (a < 0) != (b < 0)
    a = abs(a)
    b = abs(b)
    q = a // b
    r = a % b
    shift = 0
    while q < 1152921504606846976 and shift < 128:
        q *= 2
        if r >= b - r:  # not r * 2 >= b, which can pass 64 bits
            q += 1
            r -= b - r
        else:
            r *= 2
        shift += 1
    if r != 0:
        q |= 1  # sticky: the one rounding, to a float, sees it
    f = _math.ldexp(float(q), -shift)
    return -f if negative else f


# a / b to the nearest integer, a tie to the even one.
def _divide_and_round(a, b):
    q = a // b
    r = a % b
    rest = b - r
    more = r > rest if b > 0 else r < rest
    if more or (r == rest and q % 2 == 1):
        q += 1
    return q


# (m, e) with v == m * 2**e, m an odd integer or 0.
def _float_parts(v):
    if v != v:
        raise ValueError("cannot convert NaN to integer ratio")
    if v - v != 0.0:
        raise OverflowError("cannot convert Infinity to integer ratio")
    if v == 0.0:
        return (0, 0)
    f, e = _math.frexp(v)
    m = int(f * 9007199254740992.0)
    e -= 53
    while m % 2 == 0:
        m //= 2
        e += 1
    return (m, e)


_TOO_LARGE = "Python int too large to convert to C int"


# us * v to the nearest integer, a tie to the even one, exactly.
def _scale(us, v):
    m, e = _float_parts(v)
    negative = (us < 0) != (m < 0)
    a = abs(us)
    m = abs(m)
    if a == 0 or m == 0:
        return 0
    # a * m in digits of 2**20, which carry within 64 bits.
    digits = [0] * 8
    for i in range(4):
        x = (a >> (20 * i)) & 1048575
        for j in range(3):
            digits[i + j] += x * ((m >> (20 * j)) & 1048575)
    for i in range(7):
        digits[i + 1] += digits[i] >> 20
        digits[i] = digits[i] & 1048575
    # Read the bits from the top: those above the point make the result.
    r = 0
    half = False
    below = False
    for k in range(159, -1, -1):
        bit = (digits[k // 20] >> (k % 20)) & 1
        p = k + e
        if p >= 0:
            if r > 4611686018427387902:
                raise OverflowError(_TOO_LARGE)
            r = r * 2 + bit
        elif p == -1:
            half = bit == 1
        elif bit == 1:
            below = True
    for k in range(e):
        if r > 4611686018427387902:
            raise OverflowError(_TOO_LARGE)
        r *= 2
    if half and (below or r % 2 == 1):
        r += 1
    return -r if negative else r


# us / v to the nearest integer, a tie to the even one, exactly.
def _unscale(us, v):
    m, e = _float_parts(v)
    if m == 0:
        raise ZeroDivisionError("integer division or modulo by zero")
    negative = (us < 0) != (m < 0)
    a = abs(us)
    m = abs(m)
    if a == 0:
        return 0
    q = a // m
    r = a % m
    if e <= 0:
        for k in range(-e):
            if q > 4611686018427387902:
                raise OverflowError(_TOO_LARGE)
            q *= 2
            r *= 2
            if r >= m:
                q += 1
                r -= m
        if r * 2 > m or (r * 2 == m and q % 2 == 1):
            q += 1
    else:
        half = False
        below = r != 0
        for k in range(e):
            if half:
                below = True
            half = q % 2 == 1
            q //= 2
            if q == 0 and not half:
                break
        if half and (below or q % 2 == 1):
            q += 1
    return -q if negative else q


class timedelta:
    def __init__(self, days=0, seconds=0, microseconds=0, milliseconds=0, minutes=0, hours=0, weeks=0):
        a = _split(days, 1, _US_PER_DAY)
        b = _split(seconds, 86400, _US_PER_SECOND)
        c = _split(microseconds, _US_PER_DAY, 1)
        d = _split(milliseconds, 86400000, 1000)
        e = _split(minutes, 1440, 60000000)
        f = _split(hours, 24, 3600000000)
        g = _split(weeks, 1, 604800000000)
        n = a[0] + b[0] + c[0] + d[0] + e[0] + f[0] + g[0] * 7
        us = a[1] + b[1] + c[1] + d[1] + e[1] + f[1] + g[1]
        # The fractions are summed as CPython sums them, then rounded to the
        # nearest microsecond, a tie to the even total.
        part = c[2] + d[2] + b[2] + e[2] + f[2] + a[2] + g[2]
        if part != 0.0:
            w = int(part)
            r = part - w
            if r > 0.5 or (r == 0.5 and (us + w) % 2 == 1):
                w += 1
            elif r < -0.5 or (r == -0.5 and (us + w) % 2 == 1):
                w -= 1
            us += w
        n += us // _US_PER_DAY
        us = us % _US_PER_DAY
        if n > _MAX_DELTA_DAYS or n < -_MAX_DELTA_DAYS:
            if n > 2147483647 or n < -2147483648:
                raise OverflowError(_TOO_LARGE)
            raise OverflowError("days=" + str(n) + "; must have magnitude <= 999999999")
        self.days = n
        self.seconds = us // _US_PER_SECOND
        self.microseconds = us % _US_PER_SECOND

    def __repr__(self):
        args = []
        if self.days != 0:
            args.append("days=" + str(self.days))
        if self.seconds != 0:
            args.append("seconds=" + str(self.seconds))
        if self.microseconds != 0:
            args.append("microseconds=" + str(self.microseconds))
        if len(args) == 0:
            args.append("0")
        return "datetime.timedelta(" + ", ".join(args) + ")"

    def __str__(self):
        s = (str(self.seconds // 3600) + ":" + _pad(self.seconds // 60 % 60, 2) + ":" +
             _pad(self.seconds % 60, 2))
        if self.days != 0:
            s = str(self.days) + (" day, " if abs(self.days) == 1 else " days, ") + s
        if self.microseconds != 0:
            s += "." + _pad(self.microseconds, 6)
        return s

    def _seconds(self):
        return self.days * 86400 + self.seconds

    def _microseconds(self):
        if self.days > 106751990 or self.days < -106751990:
            raise OverflowError(_TOO_LARGE)
        return self._seconds() * _US_PER_SECOND + self.microseconds

    def total_seconds(self):
        if self.microseconds == 0:
            return float(self._seconds())
        if self.days > 106751990 or self.days < -106751990:
            # So large that no whole microsecond is near a rounding tie.
            return self._seconds() + self.microseconds / 1e6
        return _true_divide(self._microseconds(), _US_PER_SECOND)

    def __add__(self, other):
        if isinstance(other, timedelta):
            return timedelta(self.days + other.days, self.seconds + other.seconds,
                             self.microseconds + other.microseconds)
        if isinstance(other, date):
            return other.__add__(self)
        raise TypeError(_unsupported("+", self, other))

    def __sub__(self, other):
        if isinstance(other, timedelta):
            return timedelta(self.days - other.days, self.seconds - other.seconds,
                             self.microseconds - other.microseconds)
        raise TypeError(_unsupported("-", self, other))

    def __neg__(self):
        return timedelta(-self.days, -self.seconds, -self.microseconds)

    def __pos__(self):
        return self

    def __abs__(self):
        return -self if self.days < 0 else self

    def __mul__(self, other):
        if isinstance(other, int):
            if abs(float(self.days) * other) > 1e12 or abs(other) > 100000000000000:
                if self.days == 0 and self.seconds == 0 and self.microseconds == 0:
                    return self
                raise OverflowError(_TOO_LARGE)
            return timedelta(self.days * other, self.seconds * other, self.microseconds * other)
        if isinstance(other, float):
            return timedelta(0, 0, _scale(self._microseconds(), other))
        raise TypeError(_unsupported("*", self, other))

    def __rmul__(self, other):
        return self.__mul__(other)

    def __floordiv__(self, other):
        if isinstance(other, timedelta):
            d = other._microseconds()
            if d == 0:
                raise ZeroDivisionError("integer division or modulo by zero")
            return self._microseconds() // d
        if isinstance(other, int):
            if other == 0:
                raise ZeroDivisionError("integer division or modulo by zero")
            return timedelta(0, 0, self._microseconds() // other)
        raise TypeError(_unsupported("//", self, other))

    def __truediv__(self, other):
        if isinstance(other, timedelta):
            d = other._microseconds()
            if d == 0:
                raise ZeroDivisionError("division by zero")
            return _true_divide(self._microseconds(), d)
        if isinstance(other, int):
            if other == 0:
                raise ZeroDivisionError("integer division or modulo by zero")
            return timedelta(0, 0, _divide_and_round(self._microseconds(), other))
        if isinstance(other, float):
            return timedelta(0, 0, _unscale(self._microseconds(), other))
        raise TypeError(_unsupported("/", self, other))

    def __mod__(self, other):
        if isinstance(other, timedelta):
            d = other._microseconds()
            if d == 0:
                raise ZeroDivisionError("integer modulo by zero")
            return timedelta(0, 0, self._microseconds() % d)
        raise TypeError(_unsupported("%", self, other))

    def __divmod__(self, other):
        if isinstance(other, timedelta):
            d = other._microseconds()
            if d == 0:
                raise ZeroDivisionError("integer division or modulo by zero")
            u = self._microseconds()
            return (u // d, timedelta(0, 0, u % d))
        raise TypeError(_unsupported("divmod()", self, other))

    def _cmp(self, other):
        if self.days != other.days:
            return 1 if self.days > other.days else -1
        if self.seconds != other.seconds:
            return 1 if self.seconds > other.seconds else -1
        if self.microseconds != other.microseconds:
            return 1 if self.microseconds > other.microseconds else -1
        return 0

    def __eq__(self, other):
        if isinstance(other, timedelta):
            return self._cmp(other) == 0
        return False

    def __ne__(self, other):
        return not self.__eq__(other)

    def __lt__(self, other):
        if isinstance(other, timedelta):
            return self._cmp(other) < 0
        raise TypeError(_unordered("<", self, other))

    def __le__(self, other):
        if isinstance(other, timedelta):
            return self._cmp(other) <= 0
        raise TypeError(_unordered("<=", self, other))

    def __gt__(self, other):
        if isinstance(other, timedelta):
            return self._cmp(other) > 0
        raise TypeError(_unordered(">", self, other))

    def __ge__(self, other):
        if isinstance(other, timedelta):
            return self._cmp(other) >= 0
        raise TypeError(_unordered(">=", self, other))

    def __hash__(self):
        return hash((self.days, self.seconds, self.microseconds))

    def __bool__(self):
        return self.days != 0 or self.seconds != 0 or self.microseconds != 0


timedelta.min = timedelta(-999999999)
timedelta.max = timedelta(999999999, 86399, 999999)
timedelta.resolution = timedelta(0, 0, 1)


class IsoCalendarDate(namedtuple("IsoCalendarDate", ("year", "week", "weekday"))):
    def __repr__(self):
        return ("datetime.IsoCalendarDate(year=" + str(self.year) + ", week=" + str(self.week) +
                ", weekday=" + str(self.weekday) + ")")


def _check_date(year, month, day):
    if year < MINYEAR or year > MAXYEAR:
        raise ValueError("year " + str(year) + " is out of range")
    if month < 1 or month > 12:
        raise ValueError("month must be in 1..12")
    if day < 1 or day > _strptime.days_in_month(year, month):
        raise ValueError("day is out of range for month")


def _check_time(hour, minute, second, microsecond, fold):
    if hour < 0 or hour > 23:
        raise ValueError("hour must be in 0..23")
    if minute < 0 or minute > 59:
        raise ValueError("minute must be in 0..59")
    if second < 0 or second > 59:
        raise ValueError("second must be in 0..59")
    if microsecond < 0 or microsecond > 999999:
        raise ValueError("microsecond must be in 0..999999")
    if fold != 0 and fold != 1:
        raise ValueError("fold must be either 0 or 1")


def _check_ordinal(n):
    if n < 1:
        raise ValueError("ordinal must be >= 1")
    if n > _MAXORDINAL:
        raise ValueError("year " + str(_strptime.ord2ymd(n)[0]) + " is out of range")


def _iso_ordinal(year, week, day):
    if year < MINYEAR or year > MAXYEAR:
        raise ValueError("Year is out of range: " + str(year))
    monday = _strptime.iso_week1_monday(year)
    if week < 1 or week > 53 or (week == 53 and monday + 364 >= _strptime.iso_week1_monday(year + 1)):
        raise ValueError("Invalid week: " + str(week))
    if day < 1 or day > 7:
        raise ValueError("Invalid day: " + str(day) + " (range is [1, 7])")
    return monday + (week - 1) * 7 + day - 1


def _struct_time(year, month, day, hour, minute, second, isdst):
    n = _strptime.ymd2ord(year, month, day)
    return _time.struct_time(year, month, day, hour, minute, second, (n + 6) % 7,
                             _strptime.days_before_month(year, month) + day, isdst)


def _format_time(hour, minute, second, microsecond, timespec):
    s = _pad(hour, 2)
    if timespec == "auto":
        s += ":" + _pad(minute, 2) + ":" + _pad(second, 2)
        if microsecond != 0:
            s += "." + _pad(microsecond, 6)
        return s
    if timespec == "hours":
        return s
    s += ":" + _pad(minute, 2)
    if timespec == "minutes":
        return s
    s += ":" + _pad(second, 2)
    if timespec == "seconds":
        return s
    if timespec == "milliseconds":
        return s + "." + _pad(microsecond // 1000, 3)
    if timespec == "microseconds":
        return s + "." + _pad(microsecond, 6)
    raise ValueError("Unknown timespec value")


def _format_offset(off, sep):
    if off is None:
        return ""
    sign = "+"
    if off.days < 0:
        sign = "-"
        off = -off
    s = sign + _pad(off.seconds // 3600, 2) + sep + _pad(off.seconds // 60 % 60, 2)
    ss = off.seconds % 60
    if ss != 0 or off.microseconds != 0:
        s += sep + _pad(ss, 2)
        if off.microseconds != 0:
            s += "." + _pad(off.microseconds, 6)
    return s


# time.strftime with %f, %z, %:z and %Z replaced first.
def _strftime(format, t, microsecond, off, zone):
    out = []
    n = len(format)
    i = 0
    while i < n:
        c = format[i]
        i += 1
        if c != "%" or i >= n:
            out.append(c)
            continue
        c = format[i]
        i += 1
        if c == "f":
            out.append(_pad(microsecond, 6))
        elif c == "z":
            out.append(_format_offset(off, ""))
        elif c == "Z":
            if zone is not None:
                out.append(zone.replace("%", "%%"))
        elif c == ":" and i < n and format[i] == "z":
            i += 1
            out.append(_format_offset(off, ":"))
        else:
            out.append("%" + c)
    return _time.strftime("".join(out), t)


_ISO_ERROR = "Invalid isoformat string: "


# The ISO 8601 parsers are the C module's, which reads past the ends given to
# them up to the end of the string, and so accepts a few odd forms.
def _char(s, i):
    return s[i] if i < len(s) else "\0"


def _is_digit(c):
    return "0" <= c <= "9"


# The digits of s[i:i + count] as an int, or -1.
def _number(s, i, count):
    if i + count > len(s):
        return -1
    n = 0
    for k in range(i, i + count):
        c = s[k]
        if c < "0" or c > "9":
            return -1
        n = n * 10 + ord(c) - 48
    return n


# (year, month, day) of the ISO 8601 date in s[:n], or a year of -1.
def _parse_iso_date(s, n):
    bad = (-1, 0, 0)
    year = _number(s, 0, 4)
    if year < 0:
        return bad
    has_sep = _char(s, 4) == "-"
    i = 5 if has_sep else 4
    if _char(s, i) == "W":
        week = _number(s, i + 1, 2)
        if week < 0:
            return bad
        i += 3
        day = 1
        if i < n:
            if has_sep:
                if _char(s, i) != "-":
                    return bad
                i += 1
            day = _number(s, i, 1)
        if year < 1 or week < 1 or week > 53 or day < 1 or day > 7:
            return bad
        monday = _strptime.iso_week1_monday(year)
        if week == 53 and monday + 364 >= _strptime.iso_week1_monday(year + 1):
            return bad
        return _strptime.ord2ymd(monday + (week - 1) * 7 + day - 1)
    month = _number(s, i, 2)
    if month < 0:
        return bad
    i += 2
    if has_sep:
        if _char(s, i) != "-":
            return bad
        i += 1
    day = _number(s, i, 2)
    if day < 0:
        return bad
    return (year, month, day)


# HH[:?MM[:?SS[.,]fff...]] in s[i:end] as (status, hour, minute, second,
# microsecond): 0, 1 when it stopped before the end of the string, or -1.
def _parse_iso_clock(s, i, end):
    bad = (-1, 0, 0, 0, 0)
    v = [0, 0, 0]
    has_sep = True
    for part in range(3):
        x = _number(s, i, 2)
        if x < 0:
            return bad
        v[part] = x
        c = _char(s, i + 2)
        i += 3
        if part == 0:
            has_sep = c == ":"
        if i >= end:
            return (0 if c == "\0" else 1, v[0], v[1], v[2], 0)
        if has_sep and c == ":":
            continue
        if c == "." or c == ",":
            break
        if has_sep:
            return bad
        i -= 1
    count = min(end - i, 6)
    us = _number(s, i, count)
    if us < 0:
        return bad
    for k in range(count, 6):
        us *= 10
    i += count
    while _is_digit(_char(s, i)):
        i += 1
    return (1 if i < len(s) else 0, v[0], v[1], v[2], us)


# Where the date ends in an ISO 8601 date and time.
def _date_end(s):
    n = len(s)
    if n == 7:
        return 7
    if s[4] == "-":
        if s[5] != "W":
            return 10
        if n > 8 and s[8] == "-":
            if n == 9:
                return -1
            return 8 if n > 10 and _is_digit(s[10]) else 10
        return 8
    if s[4] == "W":
        i = 7
        while i < n and _is_digit(s[i]):
            i += 1
        if i < 9:
            return i
        return 7 if i % 2 == 0 else 8
    return 8


# The parsed time of day and its time zone.
class _IsoTime:
    def __init__(self, ok, clock, tz):
        self.ok = ok
        self.hour = clock[1]
        self.minute = clock[2]
        self.second = clock[3]
        self.microsecond = clock[4]
        self.tz = tz


def _parse_iso_time(s):
    n = len(s)
    at = n
    for i in range(n):
        if s[i] == "+" or s[i] == "-" or s[i] == "Z":
            at = i
            break
    clock = _parse_iso_clock(s, 0, at)
    if clock[0] < 0 or at == n:
        return _IsoTime(clock[0] == 0, clock, None)
    if s[at] == "Z":
        return _IsoTime(at == n - 1, clock, timezone.utc)
    off = _parse_iso_clock(s, at + 1, n)
    if off[0] != 0:
        return _IsoTime(False, clock, None)
    seconds = off[1] * 3600 + off[2] * 60 + off[3]
    if seconds == 0 and off[4] == 0:
        return _IsoTime(True, clock, timezone.utc)
    if s[at] == "-":
        return _IsoTime(True, clock, timezone(timedelta(0, -seconds, -off[4])))
    return _IsoTime(True, clock, timezone(timedelta(0, seconds, off[4])))


class date:
    def __init__(self, year, month, day):
        _check_date(year, month, day)
        self.year = year
        self.month = month
        self.day = day

    @classmethod
    def fromtimestamp(cls, timestamp):
        t = _time.localtime(timestamp)
        return cls(t.tm_year, t.tm_mon, t.tm_mday)

    @classmethod
    def today(cls):
        t = _time.localtime(_time.time())
        return cls(t.tm_year, t.tm_mon, t.tm_mday)

    @classmethod
    def fromordinal(cls, ordinal):
        _check_ordinal(ordinal)
        p = _strptime.ord2ymd(ordinal)
        return cls(p[0], p[1], p[2])

    @classmethod
    def fromisoformat(cls, date_string):
        n = len(date_string)
        if n != 7 and n != 8 and n != 10:
            raise ValueError(_ISO_ERROR + repr(date_string))
        p = _parse_iso_date(date_string, n)
        if p[0] < 0:
            raise ValueError(_ISO_ERROR + repr(date_string))
        return cls(p[0], p[1], p[2])

    @classmethod
    def fromisocalendar(cls, year, week, day):
        n = _iso_ordinal(year, week, day)
        _check_ordinal(n)
        p = _strptime.ord2ymd(n)
        return cls(p[0], p[1], p[2])

    def __repr__(self):
        name = "datetime.date" if type(self) is date else type(self).__name__
        return name + "(" + str(self.year) + ", " + str(self.month) + ", " + str(self.day) + ")"

    def _isodate(self):
        return _pad(self.year, 4) + "-" + _pad(self.month, 2) + "-" + _pad(self.day, 2)

    def isoformat(self):
        return self._isodate()

    def __str__(self):
        return self.isoformat()

    def _ctime(self, clock):
        d = str(self.day)
        if len(d) == 1:
            d = " " + d
        return (_DAYNAMES[self.isoweekday()] + " " + _MONTHNAMES[self.month] + " " + d + " " + clock +
                " " + _pad(self.year, 4))

    def ctime(self):
        return self._ctime("00:00:00")

    def strftime(self, format):
        return _strftime(format, self.timetuple(), 0, None, None)

    def __format__(self, spec):
        if spec != "":
            return self.strftime(spec)
        return str(self)

    def timetuple(self):
        return _struct_time(self.year, self.month, self.day, 0, 0, 0, -1)

    def toordinal(self):
        return _strptime.ymd2ord(self.year, self.month, self.day)

    def replace(self, year=None, month=None, day=None):
        return type(self)(self.year if year is None else year, self.month if month is None else month,
                          self.day if day is None else day)

    def weekday(self):
        return (self.toordinal() + 6) % 7

    def isoweekday(self):
        return (self.toordinal() + 6) % 7 + 1

    def isocalendar(self):
        year = self.year
        today = self.toordinal()
        monday = _strptime.iso_week1_monday(year)
        if today < monday:
            year -= 1
            monday = _strptime.iso_week1_monday(year)
        elif today >= monday + 364 and today >= _strptime.iso_week1_monday(year + 1):
            year += 1
            monday = today - (today + 6) % 7
        return IsoCalendarDate(year, (today - monday) // 7 + 1, (today - monday) % 7 + 1)

    def _shifted(self, days):
        n = self.toordinal() + days
        if n < 1 or n > _MAXORDINAL:
            raise OverflowError("date value out of range")
        p = _strptime.ord2ymd(n)
        return type(self)(p[0], p[1], p[2])

    def __add__(self, other):
        if isinstance(other, timedelta):
            return self._shifted(other.days)
        raise TypeError(_unsupported("+", self, other))

    def __sub__(self, other):
        if isinstance(other, timedelta):
            return self._shifted(-other.days)
        if isinstance(other, datetime):
            raise TypeError(_unsupported("-", self, other))
        if isinstance(other, date):
            return timedelta(self.toordinal() - other.toordinal())
        raise TypeError(_unsupported("-", self, other))

    def _cmp(self, other):
        a = (self.year * 100 + self.month) * 100 + self.day
        b = (other.year * 100 + other.month) * 100 + other.day
        return 0 if a == b else (1 if a > b else -1)

    def __eq__(self, other):
        if isinstance(other, datetime):
            return False
        if isinstance(other, date):
            return self._cmp(other) == 0
        return False

    def __ne__(self, other):
        return not self.__eq__(other)

    def __lt__(self, other):
        if isinstance(other, datetime):
            raise TypeError("can't compare datetime.datetime to datetime.date")
        if isinstance(other, date):
            return self._cmp(other) < 0
        raise TypeError(_unordered("<", self, other))

    def __le__(self, other):
        if isinstance(other, datetime):
            raise TypeError("can't compare datetime.datetime to datetime.date")
        if isinstance(other, date):
            return self._cmp(other) <= 0
        raise TypeError(_unordered("<=", self, other))

    def __gt__(self, other):
        if isinstance(other, datetime):
            raise TypeError("can't compare datetime.datetime to datetime.date")
        if isinstance(other, date):
            return self._cmp(other) > 0
        raise TypeError(_unordered(">", self, other))

    def __ge__(self, other):
        if isinstance(other, datetime):
            raise TypeError("can't compare datetime.datetime to datetime.date")
        if isinstance(other, date):
            return self._cmp(other) >= 0
        raise TypeError(_unordered(">=", self, other))

    def __hash__(self):
        return hash((self.year, self.month, self.day))


date.min = date(1, 1, 1)
date.max = date(9999, 12, 31)
date.resolution = timedelta(1)


class tzinfo:
    def tzname(self, dt):
        raise NotImplementedError("a tzinfo subclass must implement tzname()")

    def utcoffset(self, dt):
        raise NotImplementedError("a tzinfo subclass must implement utcoffset()")

    def dst(self, dt):
        raise NotImplementedError("a tzinfo subclass must implement dst()")

    def fromutc(self, dt):
        if dt.tzinfo is not self:
            raise ValueError("fromutc: dt.tzinfo is not self")
        off = dt.utcoffset()
        if off is None:
            raise ValueError("fromutc: non-None utcoffset() result required")
        dst = dt.dst()
        if dst is None:
            raise ValueError("fromutc: non-None dst() result required")
        delta = off - dst
        if delta:
            dt = dt + delta
            dst = dt.dst()
            if dst is None:
                raise ValueError("fromutc: tz.dst() gave inconsistent results; cannot convert")
        return dt + dst


# A `replace` or `combine` time zone that was not passed: None is a value.
_KEEP = tzinfo()
_NO_NAME = "<no name>"
_OFFSET_ERROR = ("offset must be a timedelta strictly between -timedelta(hours=24) and "
                 "timedelta(hours=24), not ")


class timezone(tzinfo):
    def __init__(self, offset, name=_NO_NAME):
        if offset.days < -1 or offset.days > 0 or (offset.days == -1 and offset.seconds == 0 and
                                                   offset.microseconds == 0):
            raise ValueError(_OFFSET_ERROR + repr(offset) + ".")
        self._offset = offset
        self._name = name

    def utcoffset(self, dt):
        return self._offset

    def tzname(self, dt):
        if self._name != _NO_NAME:
            return self._name
        if not self._offset:
            return "UTC"
        return "UTC" + _format_offset(self._offset, ":")

    def dst(self, dt):
        return None

    def fromutc(self, dt):
        if dt.tzinfo is not self:
            raise ValueError("fromutc: dt.tzinfo is not self")
        return dt + self._offset

    def __repr__(self):
        if self._name != _NO_NAME:
            return "datetime.timezone(" + repr(self._offset) + ", " + repr(self._name) + ")"
        if not self._offset:
            return "datetime.timezone.utc"
        return "datetime.timezone(" + repr(self._offset) + ")"

    def __str__(self):
        return self.tzname(None)

    def __eq__(self, other):
        if isinstance(other, timezone):
            return self._offset == other._offset
        return False

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self._offset)


timezone.utc = timezone(timedelta(0))
timezone.min = timezone(timedelta(-1, 60))
timezone.max = timezone(timedelta(0, 86340))
UTC = timezone.utc


# What a tzinfo's utcoffset() or dst() returned, checked.
def _checked_offset(name, off):
    if off is None:
        return None
    if off.days < -1 or off.days > 0 or (off.days == -1 and off.seconds == 0 and off.microseconds == 0):
        raise ValueError(_OFFSET_ERROR + repr(off) + ".")
    return off


class time:
    def __init__(self, hour=0, minute=0, second=0, microsecond=0, tzinfo=None, *, fold=0):
        _check_time(hour, minute, second, microsecond, fold)
        self.hour = hour
        self.minute = minute
        self.second = second
        self.microsecond = microsecond
        self.tzinfo = tzinfo
        self.fold = fold

    @classmethod
    def fromisoformat(cls, time_string):
        s = time_string
        if s[:1] == "T":
            s = s[1:]
        p = _parse_iso_time(s)
        if not p.ok:
            raise ValueError(_ISO_ERROR + repr(time_string))
        return cls(p.hour, p.minute, p.second, p.microsecond, p.tz)

    def __repr__(self):
        name = "datetime.time" if type(self) is time else type(self).__name__
        s = name + "(" + str(self.hour) + ", " + str(self.minute)
        if self.microsecond != 0:
            s += ", " + str(self.second) + ", " + str(self.microsecond)
        elif self.second != 0:
            s += ", " + str(self.second)
        if self.tzinfo is not None:
            s += ", tzinfo=" + repr(self.tzinfo)
        if self.fold != 0:
            s += ", fold=1"
        return s + ")"

    def isoformat(self, timespec="auto"):
        return (_format_time(self.hour, self.minute, self.second, self.microsecond, timespec) +
                _format_offset(self.utcoffset(), ":"))

    def __str__(self):
        return self.isoformat()

    def strftime(self, format):
        t = _time.struct_time(1900, 1, 1, self.hour, self.minute, self.second, 0, 1, -1)
        return _strftime(format, t, self.microsecond, self.utcoffset(), self.tzname())

    def __format__(self, spec):
        if spec != "":
            return self.strftime(spec)
        return str(self)

    def utcoffset(self):
        if self.tzinfo is None:
            return None
        return _checked_offset("utcoffset", self.tzinfo.utcoffset(None))

    def tzname(self):
        if self.tzinfo is None:
            return None
        return self.tzinfo.tzname(None)

    def dst(self):
        if self.tzinfo is None:
            return None
        return _checked_offset("dst", self.tzinfo.dst(None))

    def replace(self, hour=None, minute=None, second=None, microsecond=None, tzinfo=_KEEP, *, fold=None):
        return type(self)(self.hour if hour is None else hour,
                          self.minute if minute is None else minute,
                          self.second if second is None else second,
                          self.microsecond if microsecond is None else microsecond,
                          self.tzinfo if tzinfo is _KEEP else tzinfo,
                          fold=self.fold if fold is None else fold)

    def _day_us(self):
        return ((self.hour * 60 + self.minute) * 60 + self.second) * _US_PER_SECOND + self.microsecond

    # -1, 0 or 1; 2 when exactly one of them has an offset.
    def _cmp(self, other):
        a = self._day_us()
        b = other._day_us()
        if self.tzinfo is not other.tzinfo:
            x = self.utcoffset()
            y = other.utcoffset()
            if x is None:
                if y is not None:
                    return 2
            elif y is None:
                return 2
            else:
                a -= x._microseconds()
                b -= y._microseconds()
        return 0 if a == b else (1 if a > b else -1)

    def _order(self, other):
        c = self._cmp(other)
        if c == 2:
            raise TypeError("can't compare offset-naive and offset-aware times")
        return c

    def __eq__(self, other):
        if isinstance(other, time):
            return self._cmp(other) == 0
        return False

    def __ne__(self, other):
        return not self.__eq__(other)

    def __lt__(self, other):
        if isinstance(other, time):
            return self._order(other) < 0
        raise TypeError(_unordered("<", self, other))

    def __le__(self, other):
        if isinstance(other, time):
            return self._order(other) <= 0
        raise TypeError(_unordered("<=", self, other))

    def __gt__(self, other):
        if isinstance(other, time):
            return self._order(other) > 0
        raise TypeError(_unordered(">", self, other))

    def __ge__(self, other):
        if isinstance(other, time):
            return self._order(other) >= 0
        raise TypeError(_unordered(">=", self, other))

    def __hash__(self):
        off = self.utcoffset()
        n = self._day_us()
        if off is not None:
            n -= off._microseconds()
        return hash(n)


time.min = time(0, 0)
time.max = time(23, 59, 59, 999999)
time.resolution = timedelta(0, 0, 1)


class datetime(date):
    def __init__(self, year, month, day, hour=0, minute=0, second=0, microsecond=0, tzinfo=None, *, fold=0):
        _check_date(year, month, day)
        _check_time(hour, minute, second, microsecond, fold)
        self.year = year
        self.month = month
        self.day = day
        self.hour = hour
        self.minute = minute
        self.second = second
        self.microsecond = microsecond
        self.tzinfo = tzinfo
        self.fold = fold

    # The local or UTC datetime of `seconds` and `us`, without a time zone.
    @classmethod
    def _of_seconds(cls, seconds, us, utc):
        t = _time.gmtime(seconds) if utc else _time.localtime(seconds)
        fold = 0
        if not utc:
            # The second pass through a repeated hour: a day earlier the
            # clock was further ahead, and the time it gave comes again.
            day = 86400
            p = _time.localtime(seconds - day)
            now = _strptime.ymd2ord(t.tm_year, t.tm_mon, t.tm_mday) * day + t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec
            before = _strptime.ymd2ord(p.tm_year, p.tm_mon, p.tm_mday) * day + p.tm_hour * 3600 + p.tm_min * 60 + p.tm_sec
            shift = now - before - day
            if shift < 0:
                q = _time.localtime(seconds + shift)
                if (q.tm_year == t.tm_year and q.tm_yday == t.tm_yday and q.tm_hour == t.tm_hour and
                        q.tm_min == t.tm_min and q.tm_sec == t.tm_sec):
                    fold = 1
        return cls(t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, min(t.tm_sec, 59), us, None, fold=fold)

    @classmethod
    def _of_timestamp(cls, t, utc):
        if isinstance(t, float):
            if t != t:
                raise ValueError("Invalid value NaN (not a number)")
            if t > 9.2e18 or t < -9.2e18:
                raise OverflowError("timestamp out of range for platform time_t")
            seconds = int(t)
            us = round((t - seconds) * 1e6)
            if us >= 1000000:
                seconds += 1
                us -= 1000000
            elif us < 0:
                seconds -= 1
                us += 1000000
            return cls._of_seconds(seconds, us, utc)
        return cls._of_seconds(t, 0, utc)

    @classmethod
    def fromtimestamp(cls, timestamp, tz=None):
        if tz is None:
            return cls._of_timestamp(timestamp, False)
        return tz.fromutc(cls._of_timestamp(timestamp, True).replace(tzinfo=tz))

    @classmethod
    def utcfromtimestamp(cls, timestamp):
        return cls._of_timestamp(timestamp, True)

    @classmethod
    def now(cls, tz=None):
        ns = _time.time_ns()
        if tz is None:
            return cls._of_seconds(ns // 1000000000, ns % 1000000000 // 1000, False)
        return tz.fromutc(cls._of_seconds(ns // 1000000000, ns % 1000000000 // 1000, True).replace(tzinfo=tz))

    @classmethod
    def today(cls):
        ns = _time.time_ns()
        return cls._of_seconds(ns // 1000000000, ns % 1000000000 // 1000, False)

    @classmethod
    def utcnow(cls):
        ns = _time.time_ns()
        return cls._of_seconds(ns // 1000000000, ns % 1000000000 // 1000, True)

    @classmethod
    def combine(cls, date, time, tzinfo=_KEEP):
        return cls(date.year, date.month, date.day, time.hour, time.minute, time.second, time.microsecond,
                   time.tzinfo if tzinfo is _KEEP else tzinfo, fold=time.fold)

    @classmethod
    def fromisoformat(cls, date_string):
        s = date_string
        if len(s) < 7:
            raise ValueError(_ISO_ERROR + repr(s))
        end = _date_end(s)
        p = _parse_iso_date(s, end) if end >= 0 else (-1, 0, 0)
        if p[0] < 0:
            raise ValueError(_ISO_ERROR + repr(s))
        if len(s) <= end:
            return cls(p[0], p[1], p[2])
        t = _parse_iso_time(s[end + 1:])
        if not t.ok:
            raise ValueError(_ISO_ERROR + repr(s))
        return cls(p[0], p[1], p[2], t.hour, t.minute, t.second, t.microsecond, t.tz)

    @classmethod
    def strptime(cls, date_string, format):
        names = _time._zone_names()
        p = _strptime.parse(date_string, format, names[0], names[1])
        if not p.has_offset:
            return cls(p.year, p.month, p.day, p.hour, p.minute, p.second, p.fraction)
        off = timedelta(0, p.gmtoff, p.gmtoff_fraction)
        if p.zone != "":
            tz = timezone(off, p.zone)
        else:
            tz = timezone(off)
        return cls(p.year, p.month, p.day, p.hour, p.minute, p.second, p.fraction, tz)

    def utcoffset(self):
        if self.tzinfo is None:
            return None
        return _checked_offset("utcoffset", self.tzinfo.utcoffset(self))

    def tzname(self):
        if self.tzinfo is None:
            return None
        return self.tzinfo.tzname(self)

    def dst(self):
        if self.tzinfo is None:
            return None
        return _checked_offset("dst", self.tzinfo.dst(self))

    def date(self):
        return date(self.year, self.month, self.day)

    def time(self):
        return time(self.hour, self.minute, self.second, self.microsecond, fold=self.fold)

    def timetz(self):
        return time(self.hour, self.minute, self.second, self.microsecond, self.tzinfo, fold=self.fold)

    def replace(self, year=None, month=None, day=None, hour=None, minute=None, second=None,
                microsecond=None, tzinfo=_KEEP, *, fold=None):
        return type(self)(self.year if year is None else year,
                          self.month if month is None else month,
                          self.day if day is None else day,
                          self.hour if hour is None else hour,
                          self.minute if minute is None else minute,
                          self.second if second is None else second,
                          self.microsecond if microsecond is None else microsecond,
                          self.tzinfo if tzinfo is _KEEP else tzinfo,
                          fold=self.fold if fold is None else fold)

    def timetuple(self):
        d = self.dst()
        return _struct_time(self.year, self.month, self.day, self.hour, self.minute, self.second,
                            -1 if d is None else (1 if d else 0))

    def utctimetuple(self):
        off = self.utcoffset()
        n = self.toordinal() * 86400 + self._day_seconds()
        if off is not None:
            u = (self.toordinal() * 86400 + self._day_seconds()) * _US_PER_SECOND + self.microsecond
            n = (u - off._microseconds()) // _US_PER_SECOND
        if n < 86400 or n // 86400 > _MAXORDINAL:
            raise OverflowError("date value out of range")
        p = _strptime.ord2ymd(n // 86400)
        s = n % 86400
        return _struct_time(p[0], p[1], p[2], s // 3600, s // 60 % 60, s % 60, 0)

    def _day_seconds(self):
        return (self.hour * 60 + self.minute) * 60 + self.second

    # Seconds since the epoch, reading the fields as UTC.
    def _utc_seconds(self):
        return (self.toordinal() - 719163) * 86400 + self._day_seconds()

    # Seconds since the epoch, reading the fields as local time.
    def _local_seconds(self):
        t = self._utc_seconds()
        day = 86400
        a = _local(t) - t
        u1 = t - a
        t1 = _local(u1)
        if t1 == t:
            u2 = u1 + (day if self.fold else -day)
            b = _local(u2) - u2
            if a == b:
                return u1
        else:
            b = t1 - u1
        u2 = t - b
        if _local(u2) == t:
            return u2
        if t1 == t:
            return u1
        return min(u1, u2) if self.fold else max(u1, u2)

    def timestamp(self):
        off = self.utcoffset()
        if off is None:
            return self._local_seconds() + self.microsecond / 1e6
        return _true_divide(self._utc_seconds() * _US_PER_SECOND + self.microsecond - off._microseconds(),
                            _US_PER_SECOND)

    def _local_timezone(self):
        off = self.utcoffset()
        if off is None:
            ts = self._local_seconds()
            ts2 = self.replace(tzinfo=None, fold=1 - self.fold)._local_seconds()
            if ts2 != ts and (ts2 > ts) == (self.fold == 1):
                ts = ts2
        else:
            ts = (self._utc_seconds() * _US_PER_SECOND + self.microsecond - off._microseconds()) // _US_PER_SECOND
        t = _time.localtime(ts)
        return timezone(timedelta(0, t.tm_gmtoff), t.tm_zone)

    def astimezone(self, tz=None):
        if tz is None:
            return self._as_zone(self._local_timezone())
        return self._as_zone(tz)

    def _as_zone(self, tz):
        if self.tzinfo is tz:
            return self
        off = self.utcoffset()
        if off is None:
            off = self._local_timezone()._offset
        return tz.fromutc((self - off).replace(tzinfo=tz))

    def isoformat(self, sep="T", timespec="auto"):
        if len(sep) != 1:
            raise TypeError("isoformat() argument 1 must be a unicode character, not str")
        return (self._isodate() + sep +
                _format_time(self.hour, self.minute, self.second, self.microsecond, timespec) +
                _format_offset(self.utcoffset(), ":"))

    def __str__(self):
        return self.isoformat(" ")

    def __repr__(self):
        name = "datetime.datetime" if type(self) is datetime else type(self).__name__
        s = (name + "(" + str(self.year) + ", " + str(self.month) + ", " + str(self.day) + ", " +
             str(self.hour) + ", " + str(self.minute))
        if self.microsecond != 0:
            s += ", " + str(self.second) + ", " + str(self.microsecond)
        elif self.second != 0:
            s += ", " + str(self.second)
        if self.fold != 0:
            s += ", fold=1"
        if self.tzinfo is not None:
            s += ", tzinfo=" + repr(self.tzinfo)
        return s + ")"

    def ctime(self):
        return self._ctime(_format_time(self.hour, self.minute, self.second, 0, "seconds"))

    def strftime(self, format):
        return _strftime(format, self.timetuple(), self.microsecond, self.utcoffset(), self.tzname())

    def _moved(self, days, seconds, microseconds):
        us = self.microsecond + microseconds
        s = self._day_seconds() + seconds + us // _US_PER_SECOND
        n = self.toordinal() + days + s // 86400
        if n < 1 or n > _MAXORDINAL:
            raise OverflowError("date value out of range")
        s = s % 86400
        p = _strptime.ord2ymd(n)
        return type(self)(p[0], p[1], p[2], s // 3600, s // 60 % 60, s % 60, us % _US_PER_SECOND, self.tzinfo)

    def __add__(self, other):
        if isinstance(other, timedelta):
            return self._moved(other.days, other.seconds, other.microseconds)
        raise TypeError(_unsupported("+", self, other))

    def __sub__(self, other):
        if isinstance(other, timedelta):
            return self._moved(-other.days, -other.seconds, -other.microseconds)
        if isinstance(other, datetime):
            d = timedelta(self.toordinal() - other.toordinal(), self._day_seconds() - other._day_seconds(),
                          self.microsecond - other.microsecond)
            if self.tzinfo is other.tzinfo:
                return d
            x = self.utcoffset()
            y = other.utcoffset()
            if x is None:
                if y is None:
                    return d
            elif y is not None:
                return d + y - x
            raise TypeError("can't subtract offset-naive and offset-aware datetimes")
        raise TypeError(_unsupported("-", self, other))

    def _day_us(self):
        return self._day_seconds() * _US_PER_SECOND + self.microsecond

    # -1, 0 or 1; 2 when exactly one of them has an offset.
    def _cmp(self, other):
        a = self.toordinal() * _US_PER_DAY + self._day_us()
        b = other.toordinal() * _US_PER_DAY + other._day_us()
        if self.tzinfo is not other.tzinfo:
            x = self.utcoffset()
            y = other.utcoffset()
            if x is None:
                if y is not None:
                    return 2
            elif y is None:
                return 2
            else:
                a -= x._microseconds()
                b -= y._microseconds()
        return 0 if a == b else (1 if a > b else -1)

    # PEP 495: a time in a repeated or skipped hour equals none in another
    # time zone.
    def _depends_on_fold(self):
        if self.tzinfo is None:
            return False
        return self.utcoffset() != self.replace(fold=1 - self.fold).utcoffset()

    def _order(self, other):
        c = self._cmp(other)
        if c == 2:
            raise TypeError("can't compare offset-naive and offset-aware datetimes")
        return c

    def __eq__(self, other):
        if isinstance(other, datetime):
            if self._cmp(other) != 0:
                return False
            if self.tzinfo is other.tzinfo:
                return True
            return not (self._depends_on_fold() or other._depends_on_fold())
        return False

    def __ne__(self, other):
        return not self.__eq__(other)

    def __lt__(self, other):
        if isinstance(other, datetime):
            return self._order(other) < 0
        if isinstance(other, date):
            raise TypeError("can't compare datetime.datetime to datetime.date")
        raise TypeError(_unordered("<", self, other))

    def __le__(self, other):
        if isinstance(other, datetime):
            return self._order(other) <= 0
        if isinstance(other, date):
            raise TypeError("can't compare datetime.datetime to datetime.date")
        raise TypeError(_unordered("<=", self, other))

    def __gt__(self, other):
        if isinstance(other, datetime):
            return self._order(other) > 0
        if isinstance(other, date):
            raise TypeError("can't compare datetime.datetime to datetime.date")
        raise TypeError(_unordered(">", self, other))

    def __ge__(self, other):
        if isinstance(other, datetime):
            return self._order(other) >= 0
        if isinstance(other, date):
            raise TypeError("can't compare datetime.datetime to datetime.date")
        raise TypeError(_unordered(">=", self, other))

    def __hash__(self):
        n = self.toordinal() * _US_PER_DAY + self._day_us()
        off = self.replace(fold=0).utcoffset() if self.fold else self.utcoffset()
        if off is not None:
            n -= off._microseconds()
        return hash(n)


# Local time at `u`, as seconds counted as if it were UTC.
def _local(u):
    t = _time.localtime(u)
    return ((_strptime.ymd2ord(t.tm_year, t.tm_mon, t.tm_mday) - 719163) * 86400 +
            (t.tm_hour * 60 + t.tm_min) * 60 + t.tm_sec)


datetime.min = datetime(1, 1, 1)
datetime.max = datetime(9999, 12, 31, 23, 59, 59, 999999)
datetime.resolution = timedelta(0, 0, 1)
