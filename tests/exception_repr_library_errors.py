for f in (lambda: int("z"), lambda: [0][1], lambda: 1 // 0, lambda: {"a": 1}["k"], lambda: len(open("/nonexist").read()), lambda: next(iter([1][1:]))):
    try: print(f())
    except Exception as e: print(repr(e))
