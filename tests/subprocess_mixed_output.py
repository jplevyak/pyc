# CalledProcessError.output is bytes from check_output, and str from
# check_output with an encoding. Read in a handler, the handler's `e` is
# the one global exception slot, which holds every raise in the program
# (issues/172), so `repr(e.output)` sees {bytes, str}.
import subprocess

try:
    subprocess.check_output(["sh", "-c", "echo raw; exit 5"])
except subprocess.CalledProcessError as e:
    print(e.returncode, repr(e.output))
try:
    subprocess.check_output("echo text; exit 6", shell=True, encoding="utf8")
except subprocess.CalledProcessError as e:
    print(e.returncode, repr(e.output), repr(e.stdout))
