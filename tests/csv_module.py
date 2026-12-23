# The csv module (issues/207): reader, writer, dialects, DictReader and
# DictWriter, over files, StringIO, lists and generators.
import csv
import io
import os


def rows(text):
    return list(csv.reader(io.StringIO(text, newline="")))


print(rows('a,b,c\r\n1,"two, 2","say ""hi"""\r\n\r\n,,\r\n'))
print(rows('"multi\nline",x\ny'))
print(rows('a"b,"c"d,"e'))
print(list(csv.reader(["a;b;'c;d'", "x;y"], delimiter=";", quotechar="'")))
print(list(csv.reader(["a\tb", "c\t\"d\t\""], "excel-tab")))
print(list(csv.reader(["a, b,  c"], skipinitialspace=True)))
print(list(csv.reader(["a\\,b,c\\", "d"], escapechar="\\", quoting=csv.QUOTE_NONE)))
print(list(csv.reader(['a,"b"'], quoting=csv.QUOTE_NONE)))
print(list(csv.reader(['a,"b"'], quotechar=None)))
r = csv.reader(x for x in ['1,"2', '3",4', "5,6"])
for row in r:
    print(row, r.line_num)

for bad in ['"a"b', '"open']:
    try:
        print(list(csv.reader([bad], strict=True)))
    except csv.Error as e:
        print("Error:", e)
try:
    print(list(csv.reader(["a\rb"])))
except csv.Error as e:
    print("Error:", e)

out = io.StringIO()
w = csv.writer(out)
print(w.writerow(["plain", "with,comma", 'q"uote', "nl\n", " sp "]))
w.writerow(("mixed", 1, 2.5, None, True))
w.writerow([1, 2, 3])
w.writerow([""])
w.writerow([])
w.writerows([["a", "b"], ["c", "d"]])
w.writerow(x * x for x in range(4))
print(repr(out.getvalue()))


def quoted(quoting):
    out = io.StringIO()
    w = csv.writer(out, quoting=quoting, lineterminator="\n")
    w.writerow(("s", 1, 1.5, None, "", 'x"y'))
    return out.getvalue()


for q in [csv.QUOTE_MINIMAL, csv.QUOTE_ALL, csv.QUOTE_NONNUMERIC, csv.QUOTE_STRINGS, csv.QUOTE_NOTNULL]:
    print(q, repr(quoted(q)))
try:
    quoted(csv.QUOTE_NONE)
except csv.Error as e:
    print("Error:", e)
out = io.StringIO()
csv.writer(out, quoting=csv.QUOTE_NONE, escapechar="\\").writerow(["a,b", 'c"d', "e\\f"])
csv.writer(out, doublequote=False, escapechar="^").writerow(['c"d', "g^h"])
print(repr(out.getvalue()))


class pipes(csv.excel):
    delimiter = "|"
    lineterminator = "\n"


csv.register_dialect("pipes", pipes)
csv.register_dialect("semi", delimiter=";", quoting=csv.QUOTE_ALL)
print(sorted(csv.list_dialects()))
out = io.StringIO()
csv.writer(out, "pipes").writerow(["a|b", "c"])
csv.writer(out, dialect=pipes).writerow(["d", "e"])
csv.writer(out, "semi").writerow(["f", "g"])
csv.writer(out, "unix").writerow(["h", "i"])
print(repr(out.getvalue()))
d = csv.get_dialect("semi")
print(d.delimiter, d.quoting, d.escapechar, d.quotechar, repr(d.lineterminator))
csv.unregister_dialect("semi")
try:
    csv.get_dialect("semi")
except csv.Error as e:
    print("Error:", e)
try:
    csv.reader(["x"], delimiter=";;")
except TypeError as e:
    print("TypeError:", e)
try:
    csv.writer(out, quotechar=None, quoting=csv.QUOTE_ALL)
except TypeError as e:
    print("TypeError:", e)

p = "csv_module.tmp"
with open(p, "w", newline="") as f:
    dw = csv.DictWriter(f, fieldnames=["name", "city"])
    dw.writeheader()
    dw.writerow({"name": "Ann", "city": "Oslo, NO"})
    dw.writerows([{"name": "Bo"}, {"city": "Rome", "name": 'C"d'}])
    try:
        dw.writerow({"name": "x", "age": "3"})
    except ValueError as e:
        print("ValueError:", e)
with open(p, newline="") as f:
    print(repr(f.read()))
with open(p, newline="") as f:
    dr = csv.DictReader(f)
    print(dr.fieldnames)
    for rec in dr:
        print(rec["name"], "/", rec["city"], dr.line_num, rec)
with open(p) as f:
    print([rec["n"] for rec in csv.DictReader(f, ["n", "c"])])
os.remove(p)
for rec in csv.DictReader(["a,b,c", "1,2", "", "3,4,5"], restval="-"):
    print(rec)
