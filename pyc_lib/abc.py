# pyc shim for the standard `abc` module (issues/207): ABC, ABCMeta as
# `metaclass=ABCMeta`, and @abstractmethod on a method or a property.
# Instantiating a class with an abstract method left raises CPython's
# TypeError. The frontend does the work (python_ifa_dataclass.cc's
# lower_abc): it takes the decorator and the metaclass off the class.
#
# Not provided, each a compile error: ABCMeta used any other way (called,
# or subclassed), register(), __abstractmethods__, get_cache_token and the
# deprecated abstractproperty, abstractclassmethod and abstractstaticmethod.


class ABCMeta:
    pass


class ABC:
    pass


# Only reached for a function the frontend did not see in a class body.
def abstractmethod(funcobj):
    raise NotImplementedError("pyc: @abstractmethod is supported on a method written directly in a class body (issues/207)")
