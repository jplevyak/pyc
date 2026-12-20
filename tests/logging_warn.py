# Logger.warn and logging.warn: deprecated aliases of warning(). CPython
# prints a DeprecationWarning (warnings.formatwarning, to stderr) only when
# the call is in __main__, once per call site; the message is logged either
# way. The harness merges stderr into stdout, so the check is CPython's.
import logging
import sys

import logging_warn_helper

logging.basicConfig(stream=sys.stdout, format="%(levelname)s:%(name)s:%(lineno)d:%(message)s")
log = logging.getLogger("main")


def f(i):
    log.warn("in f %d", i)


for i in range(3):
    log.warn("loop %d", i)
    f(i)
logging.warn("module-level %s", "warn")
logging_warn_helper.from_helper(7)
log.warning("done")
