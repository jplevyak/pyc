import calendar
h = calendar.HTMLCalendar(calendar.SUNDAY)
print(h.formatmonth(2026, 12))
print(len(h.formatyear(2026)), h.formatyear(2026, 4)[:200])
page = h.formatyearpage(2026)
print(page[:300], len(page), h.formatyearpage(2026, 3, None)[:20])
class Marked(calendar.HTMLCalendar):
    def formatday(self, day, weekday):
        if day == 25:
            return "<td>XMAS</td>"
        return super().formatday(day, weekday)
print(Marked().formatmonth(2026, 12).count("XMAS"))
