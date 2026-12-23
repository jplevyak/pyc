# datetime's timedelta and date (issues/207).
from datetime import date, datetime, timedelta, MINYEAR, MAXYEAR

print("timedelta")
for t in [timedelta(), timedelta(1), timedelta(-1), timedelta(2, 3, 4), timedelta(hours=-5, minutes=30),
          timedelta(weeks=1, milliseconds=1500), timedelta(days=1.5), timedelta(seconds=0.1),
          timedelta(microseconds=0.5), timedelta(microseconds=1.5), timedelta(microseconds=2.5),
          timedelta(microseconds=-0.5), timedelta(days=0.1, hours=0.1, seconds=1e-6),
          timedelta.min, timedelta.max, timedelta.resolution]:
    print(t, repr(t), t.days, t.seconds, t.microseconds, bool(t), t.total_seconds())
a = timedelta(3, 7200, 5)
b = timedelta(hours=7)
print(a + b, a - b, -a, +a, abs(-a), a * 3, 3 * a, a * 0.1, 0.1 * a, a / 3, a / 0.3, a // 7)
print(a / b, a // b, a % b, divmod(a, b), -a // b, -a % b)
print(a == b, a != b, a < b, a <= b, a > b, a >= b, a == timedelta(3, 7200, 5), a == 3)
print(sorted([a, b, -a, timedelta()]), max(a, b), sum([a, b], timedelta()))
print({a: 1, b: 2}[timedelta(3, 7200, 5)], hash(a) == hash(timedelta(3, 7200, 5)))


def error(f):
    try:
        print(f())
    except (ValueError, OverflowError, ZeroDivisionError) as e:
        print(type(e).__name__, e)


error(lambda: timedelta(1000000000))
error(lambda: timedelta.max + timedelta.resolution)
error(lambda: a / 0)
error(lambda: a // 0)
error(lambda: a / timedelta())
error(lambda: a % timedelta())
error(lambda: a / 0.0)
error(lambda: a * float("nan"))
error(lambda: a * float("inf"))

print("date")
d = date(2024, 2, 29)
print(d, repr(d), d.year, d.month, d.day, d.weekday(), d.isoweekday(), d.toordinal(), d.ctime())
print(d + timedelta(1), timedelta(366) + d, d - timedelta(days=60, hours=23), d - date(2023, 1, 1))
print(d.isocalendar(), d.isocalendar().week, tuple(date(2021, 1, 3).isocalendar()))
print(d.replace(year=2020), d.replace(month=3, day=1), d.timetuple())
print(d.strftime("%Y/%m/%d %a %A %b %B %j %U %W %%"), f"{d}", f"{d:%d.%m.%y}", "{:%Y}".format(d))
print(date.fromordinal(738000), date.fromisoformat("2020-01-31"), date.fromisoformat("20200131"),
      date.fromisoformat("2020-W53-5"), date.fromisocalendar(2020, 53, 5))
print(d < date(2024, 3, 1), d <= d, d > date(2023, 12, 31), d >= date(2025, 1, 1), d == date(2024, 2, 29),
      d != date(2024, 2, 29), d == datetime(2024, 2, 29), hash(d) == hash(date(2024, 2, 29)))
print(date.min, date.max, date.resolution, MINYEAR, MAXYEAR)
print(sorted([date(2024, 1, 2), date(2023, 5, 6), date(2024, 1, 1)]))
print([str(d + timedelta(k)) for k in range(3)], date.today() >= d)
error(lambda: date(2023, 2, 29))
error(lambda: date(2023, 13, 1))
error(lambda: date(0, 1, 1))
error(lambda: date.max + timedelta(1))
error(lambda: date.fromisoformat("2020-1-31"))
error(lambda: date.fromordinal(0))
error(lambda: date.fromisocalendar(2021, 53, 1))
error(lambda: date.fromisocalendar(2021, 1, 8))


class Holiday(date):
    def name(self):
        return "holiday on " + self.isoformat()


h = Holiday(2024, 12, 25)
print(h.name(), repr(h), (h + timedelta(7)).name(), h.replace(year=2025).name(), h - d)
