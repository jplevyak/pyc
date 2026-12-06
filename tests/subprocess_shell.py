# pyc_lib/subprocess with str commands (issues/196): shedskin's
# `run(cmd, shell=True, check=True)`. Every command here is a str;
# tests/subprocess_argv.py is the list forms.
import subprocess
import sys

sys.stdout.flush()
r = subprocess.run("echo shell; echo two", shell=True, check=True)
print(r.returncode, r.args, r)

r = subprocess.run("exit 3", shell=True)
print(r.returncode, r)

try:
    subprocess.run("echo before; exit 7", shell=True, check=True)
except subprocess.CalledProcessError as e:
    print(e.returncode, e.cmd, e)

# a str without shell=True is the program alone
sys.stdout.flush()
print(subprocess.run("true").returncode)

print(repr(subprocess.check_output("printf '%s|' a b", shell=True)))
print(repr(subprocess.check_output("basename \"$(pwd)\"", shell=True, cwd="/tmp", encoding="utf8")))
try:
    subprocess.check_output("echo out; exit 1", shell=True, encoding="utf8")
except subprocess.CalledProcessError as e:
    print(e)
try:
    subprocess.run("no_such_program_pyc_test")
except FileNotFoundError as e:
    print("FileNotFoundError", e)
