# pyc_lib/platform and importlib.util.decode_source (issues/196).
import importlib.util
import platform
import subprocess

# platform agrees with uname(1).
print(platform.system() in ("Linux", "Darwin"))
print(platform.system() == subprocess.check_output(["uname", "-s"], encoding="utf8").strip())
print(platform.machine() == subprocess.check_output(["uname", "-m"], encoding="utf8").strip())
print(platform.release() == subprocess.check_output(["uname", "-r"], encoding="utf8").strip())
print(platform.version() == subprocess.check_output(["uname", "-v"], encoding="utf8").strip())
print(platform.node() == subprocess.check_output(["uname", "-n"], encoding="utf8").strip())

# decode_source: newlines, a BOM, a cookie on line 1 or 2, latin-1, and a
# second-line cookie that does not count because line 1 is code.
print(repr(importlib.util.decode_source(b"x = 1\r\ny = 2\rz = 3\n")))
print(repr(importlib.util.decode_source(b"\xef\xbb\xbfprint('bom')\n")))
print(repr(importlib.util.decode_source(b"# -*- coding: utf-8 -*-\ns = '\xc3\xa9'\n")))
print(repr(importlib.util.decode_source(b"#!/usr/bin/env python\n# vim: set fileencoding=latin-1 :\ns = '\xe9'\n")))
print(repr(importlib.util.decode_source(b"# coding=iso-8859-1\ns = '\xe9\xff'\n")))
print(repr(importlib.util.decode_source(b"x = 1\n# coding: latin-1\ns = '\xc3\xa9'\n")))
print(repr(importlib.util.decode_source(b"")))
try:
    importlib.util.decode_source(b"\xef\xbb\xbf# coding: latin-1\n")
except SyntaxError as e:
    print("SyntaxError", e)
