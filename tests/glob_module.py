# issues/207: glob, iglob, escape. Sorted: the order is the directory's.
import os, glob, tempfile
work = tempfile.TemporaryDirectory()
os.chdir(work.name)
os.makedirs("gt/a/b", exist_ok=True); os.makedirs("gt/.h/in", exist_ok=True); os.makedirs("gt/c[1]", exist_ok=True)
for p in ["gt/x.txt", "gt/y.txt", "gt/.hid.txt", "gt/a/z.txt", "gt/a/b/q.py", "gt/.h/s.txt", "gt/c[1]/k.txt", "gt/x1.py"]:
    open(p, "w").close()
if not os.path.islink("gt/ln"):
    os.symlink("nowhere", "gt/ln")
os.chdir("gt")
for pat in ["*", "*.txt", "?.txt", "[xy].txt", "[!x]*", ".*", "a/*", "*/", "*/*", "**", "**/*.txt", "a/**", "**/", "a/**/*.py", "c[[]1]/*", "x.txt", "nope", "a/", "", "./*", "../gt/*.py", "ln", "l*", "**/b/**", "a/../*", "/tm[p]", "*/b/*.py", "x*[.]p?", "//tm*", "a//z*", "b"]:
    for rec in (False, True):
        for hid in (False, True):
            print(repr(pat), rec, hid, sorted(glob.glob(pat, recursive=rec, include_hidden=hid)))
    print(sorted(glob.glob(pat, root_dir="a")), sorted(glob.glob(pat, root_dir="a", recursive=True)), sorted(glob.iglob(pat)))
print(glob.escape("a[b]*?c"), glob.glob(glob.escape("c[1]") + "/*"), glob.has_magic("a*"), glob.has_magic("a"))
os.chdir("/")
work.cleanup()
