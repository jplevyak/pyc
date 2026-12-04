# issues/197: %(process)d, %(thread)d, %(stack_info)s and the other fields
# CPython reads from the running process or the stack are refused when the
# Formatter is made, before anything is printed: a made-up value would be a
# silent wrong answer. The caller's location (%(lineno)d, %(funcName)s, ...)
# is supported since issues/217: tests/logging_caller_location.py.
import logging
import sys

logging.basicConfig(stream=sys.stdout, format="%(process)d %(message)s")
logging.warning("x")
