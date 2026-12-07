# One program that passes subprocess both a list and a str, as shedskin
# does (makefile.py:465 a str with shell=True, __init__.py:293 a list).
# CalledProcessError.cmd is a list in one raise and a str in the other, so
# CalledProcessError.__str__ is reached with two receiver CreationSets whose
# `cmd` differ, and `str(self.cmd)` must dispatch per receiver (issues/222).
import subprocess

try:
    subprocess.run(["false"], check=True)
except subprocess.CalledProcessError as e:
    print(e)
try:
    subprocess.run("exit 7", shell=True, check=True)
except subprocess.CalledProcessError as e:
    print(e)
r = subprocess.run(["true"])
print(r)
r = subprocess.run("true", shell=True)
print(r)
# shedskin's shape: uncaught, so the unhandled-exception printer formats it.
subprocess.run("exit 9", shell=True, check=True)
