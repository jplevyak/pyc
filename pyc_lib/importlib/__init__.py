# pyc shim for the standard `importlib` package (issues/196). pyc resolves
# every import at compile time, so there is no import_module and no
# finders or loaders; only importlib.util.decode_source is provided.
