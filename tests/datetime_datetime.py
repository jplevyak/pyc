# datetime's datetime, time, tzinfo and timezone (issues/207).
import time as clock
from datetime import date, datetime, time, timedelta, timezone, tzinfo, UTC


def error(f):
    try:
        print(f())
    except (ValueError, OverflowError, TypeError, NotImplementedError) as e:
        print(type(e).__name__, e)


print("naive")
d = datetime(2024, 2, 29, 13, 4, 5, 678)
print(d, repr(d), d.date(), d.time(), d.hour, d.minute, d.second, d.microsecond, d.tzinfo, d.fold)
print(repr(datetime(2024, 1, 1)), repr(datetime(2024, 1, 1, 0, 0, 7)), repr(datetime(2024, 1, 1, fold=1)))
print(d + timedelta(hours=11), timedelta(1) + d, d - timedelta(days=60, microseconds=679))
print(d - datetime(2023, 1, 1), d > datetime(2023, 1, 1), d == datetime(2024, 2, 29, 13, 4, 5, 678), d == date(2024, 2, 29))
print(d.isoformat(), d.isoformat(" "), d.isoformat(timespec="minutes"), d.isoformat("T", "milliseconds"))
print(d.strftime("%Y-%m-%d %H:%M:%S.%f [%z] [%Z] %I %p"), f"{d:%H.%M}", d.ctime(), d.timetuple())
print(d.replace(hour=0, microsecond=0), d.weekday(), d.isocalendar(), d.toordinal(), d.utcoffset(), d.tzname())
print(datetime.combine(date(2020, 1, 2), time(3, 4)), datetime.min, datetime.max, datetime.resolution)
for s in ["2020-01-02", "2020-01-02T03", "2020-01-02 03:04", "20200102T030405", "2020-01-02T03:04:05.6",
          "2020-W01-4T03:04:05Z", "2020-01-02T03:04:05.123456-05:30", "2020-01-02T03:04:05+00:00"]:
    print(repr(datetime.fromisoformat(s)))
error(lambda: datetime.fromisoformat("2020-01-02T3"))
error(lambda: datetime(2020, 1, 1, 24))
error(lambda: datetime(2020, 1, 1, 0, 60))
error(lambda: datetime(2020, 1, 1, fold=2))
error(lambda: datetime.max + timedelta(1))

print("aware")
est = timezone(timedelta(hours=-5), "EST")
ist = timezone(timedelta(hours=5, minutes=30))
a = datetime(2024, 2, 29, 23, 30, tzinfo=timezone.utc)
print(a, repr(a), a.astimezone(est), a.astimezone(ist), a.astimezone(est) == a, a.astimezone(ist) - a)
print(repr(est), repr(ist), est, ist, UTC, repr(UTC), est.utcoffset(None), ist.tzname(None), est == timezone(timedelta(hours=-5)))
print(a.timestamp(), a.astimezone(ist).timestamp(), a.astimezone(ist).utctimetuple(), a.astimezone(est).strftime("%c %z %:z %Z"))
print(datetime.fromtimestamp(1709249400.25, est), datetime.fromtimestamp(0, UTC), datetime.fromtimestamp(-1.5, UTC))
print(a.replace(tzinfo=None), a.replace(tzinfo=est), a.replace(tzinfo=est) > a, a.timetz(), hash(a) == hash(a.astimezone(ist)))
print(a == datetime(2024, 2, 29, 23, 30))
error(lambda: a < datetime(2024, 2, 29))
error(lambda: a - datetime(2024, 2, 29))
error(lambda: timezone(timedelta(1)))
error(lambda: tzinfo().utcoffset(None))


class Summer(tzinfo):
    def utcoffset(self, dt):
        return timedelta(hours=1) + self.dst(dt)

    def dst(self, dt):
        if dt is not None and 4 <= dt.month < 10:
            return timedelta(hours=1)
        return timedelta(0)

    def tzname(self, dt):
        return "SUM" if self.dst(dt) else "WIN"

    def __repr__(self):
        return "Summer()"


z = Summer()
for m in (1, 7):
    q = datetime(2024, m, 15, 12, tzinfo=z)
    print(q, repr(q), q.tzname(), q.dst(), q.astimezone(UTC), datetime(2024, m, 15, 12, tzinfo=UTC).astimezone(z), q.timetuple())

print("time")
t = time(13, 4, 5, 60000)
print(t, repr(t), t.hour, t.isoformat("seconds"), t.replace(minute=59), t.strftime("%H-%M-%S-%f"), t < time(14), t == time(13, 4, 5, 60000))
print(repr(time(1, 2, tzinfo=UTC, fold=1)), time(1, 2, tzinfo=ist), time(1, 2, tzinfo=ist) < time(1, 2, tzinfo=UTC))
print(repr(time.fromisoformat("04:05:06.7")), repr(time.fromisoformat("T0405+01:00")), time.min, time.max, bool(time(0)))
error(lambda: time.fromisoformat("4:05"))
error(lambda: time(1) < time(1, tzinfo=UTC))

print("strptime")
for s, f in [("2021-03-04 05:06:07", "%Y-%m-%d %H:%M:%S"), ("Mar 4, 21 5PM", "%b %d, %y %I%p"),
             ("4/MARCH/2021", "%d/%B/%Y"), ("2021 063", "%Y %j"), ("2021-W09-4", "%G-W%V-%u"),
             ("Thu 09 2021", "%a %W %Y"), ("12:30:01.25 +0530", "%H:%M:%S.%f %z"),
             ("2021-03-04T05:06Z", "%Y-%m-%dT%H:%M%z"), ("Thu Mar  4 05:06:07 2021", "%c"),
             ("1112", "%m%d"), ("111", "%m%d")]:
    print(repr(datetime.strptime(s, f)))
error(lambda: datetime.strptime("2021-13-04", "%Y-%m-%d"))
error(lambda: datetime.strptime("2021-02-30", "%Y-%m-%d"))
error(lambda: datetime.strptime("2021-02-03x", "%Y-%m-%d"))
error(lambda: datetime.strptime("29 Feb", "%d %b"))
error(lambda: datetime.strptime("1", "%Q"))
error(lambda: datetime.strptime("1", "%"))
error(lambda: datetime.strptime("2021 5", "%G %V"))
print(clock.strptime("4 Mar 2021 05:06", "%d %b %Y %H:%M"))
print(clock.strptime("Thu Mar  4 05:06:07 2021").tm_yday, clock.strptime("4 Mar 2021", "%d %b %Y")[:3])


class Stamp(datetime):
    def label(self):
        return "<" + self.isoformat() + ">"


stamp = Stamp(2024, 1, 31, 10)
print(stamp.label(), repr(stamp), (stamp + timedelta(1)).label(), stamp.replace(hour=2).label())
now = datetime.now()
print(now - datetime.now() <= timedelta(0), abs(datetime.now(UTC) - now.astimezone()) < timedelta(minutes=1),
      datetime.fromtimestamp(now.timestamp()) == now)
