# Imported by module_name_main_guard.py (issues/196).
def only_main():
    print("helper main ran")


print("helper name", __name__)
if __name__ == "__main__":
    only_main()
if "__main__" != __name__:
    print("helper imported")
