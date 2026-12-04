# issues/217: string's Python 2 names (letters, lowercase, uppercase,
# split, join) are not in CPython 3's module, which raises
# AttributeError; pyc refuses them at compile time with CPython's message.
import string
print(string.letters)
