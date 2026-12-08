# collections.abc: the abstract base classes, as names for annotations.
# shedskin imports Iterable and Iterator from here (issues/196) and uses
# them only in annotations, which pyc does not evaluate for typing. As in
# pyc_lib/typing.py, they are the same placeholder; isinstance against one
# and subclassing one are not supported.
from typing import _SpecialForm

Iterable = _SpecialForm()
Iterator = _SpecialForm()
Generator = _SpecialForm()
Sequence = _SpecialForm()
MutableSequence = _SpecialForm()
Mapping = _SpecialForm()
MutableMapping = _SpecialForm()
Set = _SpecialForm()
MutableSet = _SpecialForm()
Callable = _SpecialForm()
Hashable = _SpecialForm()
Sized = _SpecialForm()
Container = _SpecialForm()
Collection = _SpecialForm()
