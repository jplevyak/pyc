# Under --strict, calendar.weekday and monthrange are refused: CPython's
# weekday is an IntEnum member, whose repr() pyc's plain int does not match
# (PYC_CALENDAR_INT_DAY, pyc_lib/calendar.py). The rest stays available.
import calendar

print(calendar.month(2026, 12))
print(calendar.weekday(2026, 12, 23) + 1)
print(calendar.monthrange(2026, 12))
