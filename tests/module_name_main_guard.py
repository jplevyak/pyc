# issues/196: `if __name__ == "__main__":` in an imported module is False and
# its body is never analysed; in the program it is True. pyc folds a
# comparison of an unstored module `__name__` with a str literal at lowering.
import module_name_guard_helper
import module_name_guard_store_helper

print("top name", __name__)
if __name__ == "__main__":
    print("top is main")
if __name__ != "__main__":
    print("never")
if __name__ == "module_name_main_guard":
    print("never either")
