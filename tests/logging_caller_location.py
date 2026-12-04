# issues/217: a LogRecord's caller location -- %(filename)s, %(module)s,
# %(lineno)d, %(funcName)s and the record's pathname -- is the user's call,
# filled at each call site by pyc (`p=__pyc_call_site__`), where CPython
# reads the stack frame. A multi-line call reports its first line.
import logging

logging.basicConfig(format="%(filename)s|%(module)s|%(lineno)d|%(funcName)s|%(levelname)s|%(message)s",
                    level=logging.DEBUG)
log = logging.getLogger("x")


class Show(logging.Handler):
    def emit(self, record):
        print(record.pathname.startswith("/"), record.pathname.endswith("/logging_caller_location.py"),
              record.filename, record.module, record.lineno, record.funcName)


def f():
    log.info("in f")
    logging.warning(
        "multi %d",
        3)


class C:
    def m(self):
        log.error("in m")


f()
C().m()
log.debug("top")
g = lambda: log.info("lam")
g()
log.log(logging.INFO, "via log")
logging.critical("module %s", "crit")
logging.fatal("fatal")
s = logging.getLogger("show")
s.propagate = False
s.addHandler(Show())
s.warning("shown")
print("%-12s|%5d|" % (logging.LogRecord("n", 20, "/a/b/c.py", 7, "m", (), None).module,
                      logging.LogRecord("n", 20, "/a/b/c.py", 7, "m", (), None).lineno))
# A `*t` call goes through an unpack wrapper, which must keep the user's site.
t = ("star %d", 5)
logging.warning(*t)
