# issues/207: shutil's copies, trees, moves and lookups, and their errors.
import os, shutil, stat, tempfile
work = tempfile.TemporaryDirectory()
os.chdir(work.name)
os.makedirs("st/a/b"); os.makedirs("st/d")
def w(p, s):
    with open(p, "w") as f: f.write(s)
w("st/a/x.txt", "x" * 300000); w("st/a/b/y.pyc", "y"); w("st/a/b/z.py", "z")
os.chmod("st/a/x.txt", 0o751); os.utime("st/a/x.txt", ns=(10**18, 10**18 + 7))
os.symlink("x.txt", "st/a/ln"); os.symlink("gone", "st/a/bad"); os.symlink("b", "st/a/dl")
def tree(d):
    r = []
    for top, ds, fs in os.walk(d):
        for n in ds + fs:
            p = os.path.join(top, n)
            r.append((p, os.path.islink(p), stat.filemode(os.lstat(p).st_mode)[:4]))
    for x in sorted(r): print(x)
def t(name, f):
    try:
        print(name, f())
    except shutil.SameFileError as e:
        print(name, "same", e)
    except shutil.Error as e:
        print(name, "Error", e)
    except OSError as e:
        print(name, type(e).__name__, e, e.errno)
t("copy", lambda: shutil.copy("st/a/x.txt", "st/d"))
t("copy2", lambda: shutil.copy2("st/a/x.txt", "st/d/x2"))
print(os.stat("st/d/x2").st_mtime_ns, os.stat("st/d/x.txt").st_mtime_ns != 10**18 + 7, os.path.getsize("st/d/x2"))
print(oct(os.stat("st/d/x.txt").st_mode), oct(os.stat("st/d/x2").st_mode))
t("copyfile", lambda: shutil.copyfile("st/a/x.txt", "st/d/x3"))
t("samefile", lambda: shutil.copyfile("st/a/x.txt", "st/a/x.txt"))
t("nosrc", lambda: shutil.copyfile("st/nope", "st/d/q"))
t("isdir", lambda: shutil.copyfile("st/a/x.txt", "st/d"))
t("nodir", lambda: shutil.copyfile("st/a/x.txt", "st/nodir/"))
t("link", lambda: shutil.copy2("st/a/ln", "st/d/ln", follow_symlinks=False))
t("tree1", lambda: shutil.copytree("st/a", "st/t1", symlinks=True))
t("tree2", lambda: shutil.copytree("st/a", "st/t2", ignore=shutil.ignore_patterns("*.pyc", "bad")))
t("tree3", lambda: shutil.copytree("st/a", "st/t2"))
t("tree4", lambda: shutil.copytree("st/a", "st/t2", dirs_exist_ok=True, ignore_dangling_symlinks=True))
t("tree5", lambda: shutil.copytree("st/a", "st/t5", copy_function=shutil.copy))
t("treeno", lambda: shutil.copytree("st/zz", "st/t6"))
tree("st")
t("mv", lambda: shutil.move("st/d/x3", "st/d/x4"))
t("mvd", lambda: shutil.move("st/d/", "st/t1"))
t("mvd2", lambda: shutil.move("st/t2/x.txt", "st/t1"))
t("mvself", lambda: shutil.move("st/t1", "st/t1/d"))
t("mvno", lambda: shutil.move("st/no", "st/no2"))
t("rmfile", lambda: shutil.rmtree("st/a/x.txt"))
t("rmno", lambda: shutil.rmtree("st/nope"))
t("rmign", lambda: shutil.rmtree("st/nope", ignore_errors=True))
t("rmt", lambda: shutil.rmtree("st/t1"))
tree("st")
print(os.path.basename(shutil.which("sh")), shutil.which("nope-zz"), shutil.which("/bin/sh"), shutil.which("sh", path="/x:/bin"), shutil.which("sh", path=""), shutil.which("./sh"))
os.environ["COLUMNS"] = "91"; os.environ["LINES"] = "abc"
print(shutil.get_terminal_size(), shutil.get_terminal_size((10, 20)).lines)
print(isinstance(shutil.SameFileError("x"), shutil.Error), issubclass(shutil.Error, OSError))
shutil.rmtree("st")
print(os.path.exists("st"))
os.chdir("/")
work.cleanup()
