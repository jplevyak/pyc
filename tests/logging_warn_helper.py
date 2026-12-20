import logging

log = logging.getLogger("helper")


def from_helper(n):
    # Outside __main__: CPython's default filters hide the DeprecationWarning.
    log.warn("helper %d", n)
