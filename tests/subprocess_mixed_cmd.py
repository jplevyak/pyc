# One program that passes subprocess both a list and a str, as shedskin
# does (makefile.py:465 a str with shell=True, __init__.py:293 a list).
# CalledProcessError.cmd is then a list in one raise and a str in the
# other. Reading e.output after both run() and check_output() is the same
# shape: it is None, bytes or str by the call that raised.
import subprocess

try:
    subprocess.run(["false"], check=True)
except subprocess.CalledProcessError as e:
    print(e)
try:
    subprocess.run("exit 7", shell=True, check=True)
except subprocess.CalledProcessError as e:
    print(e)
try:
    subprocess.check_output(["sh", "-c", "echo raw; exit 5"])
except subprocess.CalledProcessError as e:
    print(e.returncode, repr(e.output))
try:
    subprocess.check_output("echo text; exit 6", shell=True, encoding="utf8")
except subprocess.CalledProcessError as e:
    print(e.returncode, repr(e.output), repr(e.stdout))
