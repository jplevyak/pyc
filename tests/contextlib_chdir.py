import os, tempfile
from contextlib import chdir
here = os.getcwd()
with tempfile.TemporaryDirectory() as d:
    with chdir(d):
        print(os.path.realpath(os.getcwd()) == os.path.realpath(d))
print(os.getcwd() == here)
