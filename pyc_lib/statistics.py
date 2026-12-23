# pyc shim for the standard `statistics` module (issues/207), CPython 3.12's
# results bit for bit: CPython computes with Fractions and rounds once, and
# here the same exact sums are held as lists of floats whose exact sum is the
# value (math.fsum rounds such a list correctly, so its sign is exact too).
#
# mean, median, variance and pvariance of ints are an int or a float by VALUE
# in CPython, which has no static type: pyc widens them to float with a
# warning, and --strict refuses them. Everything else has one type.
#
# Not provided: harmonic_mean and NormalDist.
import math
from bisect import bisect_left, bisect_right
from collections import Counter, namedtuple


class StatisticsError(ValueError):
    pass


LinearRegression = namedtuple("LinearRegression", ("slope", "intercept"))


# Appends floats whose exact sum is x*y.
def _add_prod(out, x, y):
    p = x * y
    out.append(p)
    out.append(math._fma(x, y, -p))


# Of two adjacent floats, the one whose significand is even.
def _even(a, b):
    m, e = math.frexp(a)
    return b if int(m * 9007199254740992.0) % 2 else a


# sum(terms) / d, correctly rounded; d is an integer below 2**53.
def _div(terms, d):
    q = math.fsum(terms) / d
    if q == 0.0:
        return q
    while True:
        rest = terms[:]
        _add_prod(rest, -q, d)
        r = math.fsum(rest)
        if r == 0.0:
            return q
        other = math.nextafter(q, math.inf if r > 0.0 else -math.inf)
        _add_prod(rest, -(other - q) / 2.0, d)
        past = math.fsum(rest)
        if past == 0.0:
            return _even(q, other)
        if (past > 0.0) != (r > 0.0):
            return q
        q = other


# The sign of sum(terms) - d * (s + h)**2, where h is half an ulp of s.
def _square_cmp(terms, d, s, h):
    rest = terms[:]
    sq = []
    _add_prod(sq, s, s)
    sq.append(2.0 * h * s)
    sq.append(h * h)
    for t in sq:
        _add_prod(rest, -t, d)
    return math.fsum(rest)


# sqrt(sum(terms) / d), correctly rounded.
def _sqrt_div(terms, d):
    s = math.sqrt(_div(terms, d))
    if s == 0.0:
        return s
    while True:
        up = math.nextafter(s, math.inf)
        c = _square_cmp(terms, d, s, (up - s) / 2.0)
        if c == 0.0:
            return _even(s, up)
        if c > 0.0:
            s = up
            continue
        down = math.nextafter(s, 0.0)
        c = _square_cmp(terms, d, s, (down - s) / 2.0)
        if c == 0.0:
            return _even(s, down)
        if c < 0.0:
            s = down
            continue
        return s


# The data as floats, exactly.
def _floats(xs):
    out = []
    for x in xs:
        f = float(x)
        if isinstance(x, int) and int(f) != x:
            raise OverflowError("pyc: statistics needs ints a float can hold exactly")
        out.append(f)
    return out


# A power of two near the largest magnitude, so that scaled squares neither
# overflow nor lose their low halves.
def _scale(fs):
    m = 0.0
    for f in fs:
        if abs(f) > m:
            m = abs(f)
    frac, e = math.frexp(m)
    return e


def _all_finite(fs):
    for f in fs:
        if not math.isfinite(f):
            return False
    return True


# An int result of int data is an int, as CPython's _convert.
def _convert(q, terms, d, x):
    if isinstance(x, int):
        rest = terms[:]
        _add_prod(rest, -q, d)
        if math.fsum(rest) == 0.0 and q == math.floor(q):
            return int(q)
    return q


def mean(data):
    xs = [x for x in data]
    n = len(xs)
    if n < 1:
        raise StatisticsError("mean requires at least one data point")
    fs = _floats(xs)
    if not _all_finite(fs):
        total = 0.0  # inf or nan; fsum raises on inf - inf
        for f in fs:
            total += f
        return total
    e = _scale(fs)
    terms = [math.ldexp(f, -e) for f in fs]
    q = _div(terms, float(n))
    if isinstance(xs[0], int):
        whole = math.ldexp(q, e)
        return _convert(whole, fs, float(n), xs[0])
    return math.ldexp(q, e)


def fmean(data, weights=None):
    xs = [float(x) for x in data]
    n = len(xs)
    if weights is None:
        total = math.fsum(xs)
        if not n:
            raise StatisticsError("fmean requires at least one data point")
        return total / n
    ws = [float(w) for w in weights]
    if len(ws) != n:
        raise StatisticsError("data and weights must be the same length")
    num = math._sumprod_float(xs, ws)
    den = math.fsum(ws)
    if not den:
        raise StatisticsError("sum of weights must be non-zero")
    return num / den


def geometric_mean(data):
    logs = []
    for x in data:
        if x <= 0:
            raise StatisticsError("geometric mean requires a non-empty dataset containing positive numbers")
        logs.append(math.log(x))
    if not logs:
        raise StatisticsError("geometric mean requires a non-empty dataset containing positive numbers")
    return math.exp(math.fsum(logs) / len(logs))


def median(data):
    xs = sorted(data)
    n = len(xs)
    if n == 0:
        raise StatisticsError("no median for empty data")
    if n % 2 == 1:
        return xs[n // 2]
    i = n // 2
    return (xs[i - 1] + xs[i]) / 2


def median_low(data):
    xs = sorted(data)
    n = len(xs)
    if n == 0:
        raise StatisticsError("no median for empty data")
    if n % 2 == 1:
        return xs[n // 2]
    return xs[n // 2 - 1]


def median_high(data):
    xs = sorted(data)
    n = len(xs)
    if n == 0:
        raise StatisticsError("no median for empty data")
    return xs[n // 2]


def median_grouped(data, interval=1.0):
    xs = sorted(data)
    n = len(xs)
    if not n:
        raise StatisticsError("no median for empty data")
    x = xs[n // 2]
    i = bisect_left(xs, x)
    j = bisect_right(xs, x, i)
    width = float(interval)
    low = float(x) - width / 2.0
    return low + width * (n / 2 - i) / (j - i)


def mode(data):
    pairs = Counter(iter(data)).most_common(1)
    if not pairs:
        raise StatisticsError("no mode for empty data")
    return pairs[0][0]


def multimode(data):
    counts = Counter(iter(data))
    out = []
    maxcount = 0
    for k in counts:
        if counts[k] > maxcount:
            maxcount = counts[k]
    for k in counts:
        if counts[k] == maxcount:
            out.append(k)
    return out


# The exact sum of squared deviations as (terms, divisor, exponent): the sum
# is sum(terms) / divisor * 2**(2*exponent).
def _ss(xs, c):
    if c is not None:
        fs = _floats([(x - c) * (x - c) for x in xs])
        return (fs, 1, 0)
    n = len(xs)
    fs = _floats(xs)
    e = _scale(fs)
    # Equal data has exactly no spread, whatever its size.
    terms = []
    partials = []
    fn = float(n)
    for f in fs:
        x = math.ldexp(f, -e)
        p = x * x
        _add_prod(terms, p, fn)
        _add_prod(terms, math._fma(x, x, -p), fn)
        i = 0
        for y in partials[:]:
            if abs(x) < abs(y):
                t = x
                x = y
                y = t
            hi = x + y
            lo = y - (hi - x)
            if lo != 0.0:
                partials[i] = lo
                i += 1
            x = hi
        del partials[i:]
        partials.append(x)
    for a in partials:
        for b in partials:
            _add_prod(terms, -a, b)
    return (terms, n, e)


def _variance(xs, c, dof):
    terms, d, e = _ss(xs, c)
    if not _all_finite(terms):
        return math.nan
    return math.ldexp(_div(terms, float(d * dof)), 2 * e)


def _stdev(xs, c, dof):
    terms, d, e = _ss(xs, c)
    if not _all_finite(terms):
        return math.nan
    return math.ldexp(_sqrt_div(terms, float(d * dof)), e)


def _int_if_whole(v, x):
    if isinstance(x, int):
        if v == math.floor(v):
            return int(v)
    return v


def variance(data, xbar=None):
    xs = [x for x in data]
    if len(xs) < 2:
        raise StatisticsError("variance requires at least two data points")
    return _int_if_whole(_variance(xs, xbar, len(xs) - 1), xs[0])


def pvariance(data, mu=None):
    xs = [x for x in data]
    if len(xs) < 1:
        raise StatisticsError("pvariance requires at least one data point")
    return _int_if_whole(_variance(xs, mu, len(xs)), xs[0])


def stdev(data, xbar=None):
    xs = [x for x in data]
    if len(xs) < 2:
        raise StatisticsError("stdev requires at least two data points")
    return _stdev(xs, xbar, len(xs) - 1)


def pstdev(data, mu=None):
    xs = [x for x in data]
    if len(xs) < 1:
        raise StatisticsError("pstdev requires at least one data point")
    return _stdev(xs, mu, len(xs))


def quantiles(data, *, n=4, method="exclusive"):
    if n < 1:
        raise StatisticsError("n must be at least 1")
    xs = sorted(data)
    ld = len(xs)
    if ld < 2:
        raise StatisticsError("must have at least two data points")
    result = []
    if method == "inclusive":
        m = ld - 1
        for i in range(1, n):
            j = i * m // n
            delta = i * m - j * n
            result.append((xs[j] * (n - delta) + xs[j + 1] * delta) / n)
        return result
    if method == "exclusive":
        m = ld + 1
        for i in range(1, n):
            j = i * m // n
            if j < 1:
                j = 1
            elif j > ld - 1:
                j = ld - 1
            delta = i * m - j * n
            result.append((xs[j - 1] * (n - delta) + xs[j] * delta) / n)
        return result
    raise ValueError("Unknown method: " + repr(method))


def _centered(x):
    xbar = math.fsum(x) / len(x)
    return [xi - xbar for xi in x]


def covariance(x, y):
    n = len(x)
    if len(y) != n:
        raise StatisticsError("covariance requires that both inputs have same number of data points")
    if n < 2:
        raise StatisticsError("covariance requires at least two data points")
    return math._sumprod_float(_centered(x), _centered(y)) / (n - 1)


# Ranks centred on zero, ties averaged.
def _rank(x):
    n = len(x)
    pairs = sorted([(x[k], k) for k in range(n)])
    result = [0.0] * n
    i = 0
    while i < n:
        value = pairs[i][0]
        j = i
        while j < n and pairs[j][0] == value:
            j += 1
        rank = (n - 1) / -2 - 1 + i + (j - i + 1) / 2
        for k in range(i, j):
            result[pairs[k][1]] = rank
        i = j
    return result


def correlation(x, y, *, method="linear"):
    n = len(x)
    if len(y) != n:
        raise StatisticsError("correlation requires that both inputs have same number of data points")
    if n < 2:
        raise StatisticsError("correlation requires at least two data points")
    if method != "linear" and method != "ranked":
        raise ValueError("Unknown method: " + repr(method))
    if method == "ranked":
        a = _rank(x)
        b = _rank(y)
    else:
        a = _centered(x)
        b = _centered(y)
    sxy = math._sumprod_float(a, b)
    d = math.sqrt(math._sumprod_float(a, a) * math._sumprod_float(b, b))
    if d == 0.0:
        raise StatisticsError("at least one of the inputs is constant")
    return sxy / d


def linear_regression(x, y, *, proportional=False):
    n = len(x)
    if len(y) != n:
        raise StatisticsError("linear regression requires that both inputs have same number of data points")
    if n < 2:
        raise StatisticsError("linear regression requires at least two data points")
    a = [float(v) for v in x]
    b = [float(v) for v in y]
    xbar = 0.0
    ybar = 0.0
    if not proportional:
        xbar = math.fsum(a) / n
        ybar = math.fsum(b) / n
        a = [v - xbar for v in a]
        b = [v - ybar for v in b]
    sxy = math._sumprod_float(a, b) + 0.0
    sxx = math._sumprod_float(a, a)
    if sxx == 0.0:
        raise StatisticsError("x is constant")
    slope = sxy / sxx
    intercept = 0.0 if proportional else ybar - slope * xbar
    return LinearRegression(slope, intercept)
