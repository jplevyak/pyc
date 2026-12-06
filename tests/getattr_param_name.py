# issues/219: getattr/hasattr whose name is a parameter each caller passes a
# different literal (shedskin makefile.py:451). The helper splits by the string.
class Config:
    def __init__(self):
        self.cflags = ["-O2"]
        self.ldflags = ["-lm"]
        self.strict = False

    def _add(self, attr, prefix, *entries):
        assert hasattr(self, attr), f"Invalid attribute: {attr}"
        _list = getattr(self, attr)
        for entry in entries:
            if entry in _list:
                continue
            _list.append(f"{prefix}{entry}")

    def add_cflags(self, *e):
        self._add("cflags", "-", *e)

    def add_ldflags(self, *e):
        self._add("ldflags", "-l", *e)


c = Config()
c.add_cflags("g", "Wall")
c.add_ldflags("gc", "m")
print(c.cflags, c.ldflags)
