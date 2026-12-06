# pyc_lib/subprocess with argument lists (issues/196). Every command here
# is a list; tests/subprocess_shell.py is the str forms.
import os
import subprocess
import sys

sys.stdout.flush()
r = subprocess.run(["sh", "-c", "echo child; exit 0"], check=True)
print(r.returncode, r.args, r.stdout is None, r.stderr is None)
print(r)
r.check_returncode()

r = subprocess.run(["sh", "-c", "exit 3"])
print(r.returncode, r)
try:
    r.check_returncode()
except subprocess.CalledProcessError as e:
    print("check_returncode:", e)

# shell=True with a list: the first element is the command line.
r = subprocess.run(["exit 4"], shell=True, check=False)
print(r.returncode, r)

try:
    subprocess.run(["false"], check=True)
except subprocess.CalledProcessError as e:
    print("CalledProcessError", e.returncode, e.cmd, e)
try:
    subprocess.run(["sh", "-c", "kill -9 $$"], check=True)
except subprocess.CalledProcessError as e:
    print(e.returncode, e)
except subprocess.SubprocessError:
    print("not reached")

# cwd, as a str and as a path-like
os.makedirs("subprocess_argv_dir", exist_ok=True)
sys.stdout.flush()
subprocess.run(["sh", "-c", "basename \"$(pwd)\""], cwd="subprocess_argv_dir", check=True)
os.rmdir("subprocess_argv_dir")

# check_output: bytes, str with newline translation, cwd, a failure
print(repr(subprocess.check_output(["printf", "a\\r\\nb\\n"])))
print(repr(subprocess.check_output(["printf", "a\\r\\nb\\rc\\n"], encoding="utf8")))
print(repr(subprocess.check_output(["pwd"], cwd="/", encoding="utf8")))
big = subprocess.check_output(["sh", "-c", "i=0; while [ $i -lt 20000 ]; do echo line$i; i=$((i+1)); done"])
print(len(big), big[:12], big[-11:])
try:
    subprocess.check_output(["sh", "-c", "echo partial; exit 2"], encoding="utf8")
except subprocess.CalledProcessError as e:
    print(e)
try:
    subprocess.check_output(["sh", "-c", "echo raw; exit 5"])
except subprocess.CalledProcessError as e:
    print(e.returncode, e)

# the environment is inherited
os.environ["PYC_SUBPROCESS_TEST"] = "inherited"
print(subprocess.check_output(["sh", "-c", "echo $PYC_SUBPROCESS_TEST"], encoding="utf8").strip())


# shedskin's makefile.py:67 idiom: a missing program is FileNotFoundError.
def get_output(cmd):
    try:
        return subprocess.check_output(cmd.split(), encoding="utf8").strip()
    except FileNotFoundError:
        return None


print(get_output("echo found"))
print(get_output("no_such_program_pyc_test --version"))
try:
    subprocess.run(["no_such_program_pyc_test"])
except FileNotFoundError as e:
    print("FileNotFoundError", e)
try:
    subprocess.run(["/etc"])
except PermissionError as e:
    print("PermissionError", e)
try:
    subprocess.run(["true"], cwd="/no/such/dir")
except FileNotFoundError as e:
    print("FileNotFoundError", e)
try:
    subprocess.run(["echo", "a\0b"])
except ValueError as e:
    print("ValueError", e)
