# 217 — which `pyc_lib` gaps are necessarily dynamic, and which are only unported

**Status:** open, tracking. Surveyed 2026-12-03 from the open and
closed-on-landing library issues ([195](195-typing-and-dataclasses.md),
[197](197-logging.md), [202](202-os-and-pathlib.md), [205](205-textwrap.md),
[206](206-argparse.md), [207](207-core-library-batch.md), [208](208-enum.md),
[210](210-re-complete.md), [213](213-functools-partial-and-total-ordering.md)…[216](216-dataclasses-functions-and-operator-getters.md)).
Not re-measured module by module: each row says what its issue records.

## The question

Can each library in `pyc_lib/` be completed under `--strict`, which allows
CPython semantics or a compile error and nothing else (README rule 1)?
A gap is **necessarily dynamic** when CPython makes a value's TYPE, or an
attribute's NAME, depend on a run-time value, so that no contour split can
type it. Every other gap is porting work or a general pyc defect, and is
completable.

## Answer

Only `argparse` is dynamic as a whole. Everywhere else the dynamic part
is one function, or the non-constant form of an argument whose constant
form is static, and pyc already lowers constant forms per call site
(`attrgetter`, `methodcaller`: 216).

### Necessarily dynamic (only a constant form can be static)

| what | why | constant form |
| --- | --- | --- |
| `argparse` ([206](206-argparse.md), refused at the import) | `Namespace` attributes are named by strings and typed by `type=`/`nargs`/`action` at run time | constant `add_argument` calls could become a generated class; 206 records the options |
| `re.findall` with a run-time pattern ([210](210-re-complete.md) item 1) | element type is `str` or a tuple by the pattern's group count | a constant pattern parsed at compile time: static |
| `logging.getLevelName` ([197](197-logging.md)) | an unknown name returns `"Level X"` (str), a known one an int: the type depends on the value, not the argument's type | none |
| `logging.config` | builds handlers from dicts or files by class name | none |
| `attrgetter`/`methodcaller` with a non-constant name | an attribute read by a run-time name | done for constants (216) |
| `Enum('Color', names)`, `make_dataclass(...)` with run-time fields | a class made at run time | constant arguments could be lowered as `@dataclass`/`Enum` classes are |
| `typing.TypedDict` | a `dict` whose values differ in type: a union with no representation; a record instead would make `isinstance(d, dict)` False | none under rule 1 |

### Completable: unported, or blocked on a general pyc fix

| module | remaining gaps | kind |
| --- | --- | --- |
| `bisect`, `heapq`, `struct`, `array`, `colorsys`, `fnmatch`, `getopt`, `hashlib`, `copy`, `textwrap`, `itertools`, `math`, `random`, `time` | none dynamic; results past 64 bits wrap ([177](177-int64-overflow-at-run-time-is-silent.md)); str widths count UTF-8 bytes ([203](203-str-counts-utf8-bytes.md)) | general |
| `os`, `os.path`, `pathlib` ([202](202-os-and-pathlib.md)) | `scandir`, `chmod`, Windows flavour, bytes paths: unported. `OSError.errno`/`.filename`: exceptions carry one string. Encodings: 203. `os.environ[k]` KeyError: [175](175-an-exception-raised-in-an-operator-method-does-not-propagate.md). Binary `Path.open()`: the mode is a variable inside `open`, but a literal at the user's call, so a split on it is static | porting, general |
| `dataclasses` ([195](195-typing-and-dataclasses.md)) | `order=`, `unsafe_hash`, `kw_only`, `slots`, `InitVar`: AST rewrites like the existing ones. Frozen non-field store: a generated setter. `__repr__` recursion guard: plain code. `__eq__` returning `NotImplemented`: general | porting |
| `typing.NamedTuple`, `collections.namedtuple` (constant fields) | **done 2026-12-06** ([220](closed/220-a-tuple-that-carries-its-class.md)): a tuple CreationSet that carries its class. `_replace`, `_asdict`, `_make` and a computed field list are refused | done |
| `enum` ([208](208-enum.md)) | `Flag`, `IntFlag`: unported. `IntEnum`, `StrEnum`: an int/str subclass that carries attributes | porting, representation |
| `collections` ([207](207-core-library-batch.md)) | `Counter`, `OrderedDict`, `defaultdict` subclass `dict` since 2026-12-06 ([221](221-subclasses-of-int-str-and-dict.md)). `defaultdict` repr: the factory is known statically, pyc cannot print a class's repr | representation |
| `logging` (197) | **Caller location done 2026-12-03:** `%(pathname)s`, `%(filename)s`, `%(module)s`, `%(lineno)d`, `%(funcName)s`, byte for byte with CPython on both backends and under `--strict` (`tests/logging_caller_location.py`). The mechanism is general, not a logging lowering: a parameter default `p=__pyc_call_site__` is filled at each call with the caller's `(pathname, lineno, funcName)`, as C++'s `std::source_location::current()` is. ifa asks `IFACallbacks::has_call_site_default(f)` and then builds `f`'s default/signature wrapper per call site (`pattern.cc`, `Matcher::build`); one type of constant, so no contour. Each public logging function takes `_pyc_caller=__pyc_call_site__` and passes it on explicitly, so the location is the user's call however deep the library goes. A `*t` call (`logging.warning(*t)`) goes through `unpack_wrapper`, which is per call site too and forwards with the user's call AST; before that it reported `logging.py:621 warning`, a silent wrong answer. A generator expression's frame is `<genexpr>`, as CPython's, since generator expressions became lazy (2026-12-10). Corpus (against `check__default__32acb9c9`): every verdict unchanged; with `__pyc_call_site__` bound in `__pyc__/00_runtime.py` every program paid +3 CreationSets for the global's tuple (`check__default__52efa4e0+251c7f9d`, 3157/926), so it is bound in `logging.py` instead and the totals are the baseline's, 3080/881 (`compile__default__52efa4e0+f5c5d136`; `solitaire` −2 from the `string` change). Remaining: `%(process)d`, `%(thread)d`, `{`/`$` styles, `handlers`, `LoggerAdapter`: unported. `exception()`/`exc_info`: needs tracebacks, large but static. A dict as the only argument: a second type for `args`, per call site | porting |
| `string` (207) | **done 2026-12-03.** The Python 2 names (`letters`, `lowercase`, `uppercase`, `split`, `join`) were provided with no flag, a rule 2 defect. Nothing in the corpus, the suite or `pyc_lib` used them, so they were removed rather than flagged: a use is now CPython's `module 'string' has no attribute 'letters'`, at compile time (`tests/string_python2_names_refused.py`). `printable` now reads `ascii_letters`; its value and `capwords` are checked against CPython in `tests/string_module.py` | done |

### Still blocked: `{None, int}` that is read

`Match.lastindex` is `None` when no group matched (210 item 2). That is a
read `{None, int}`, refused in every mode
([048](closed/048-none-int-field-pair-runtime-abort.md)), not dynamic: it is a
representation question, and 048's permissive sentinel would not make it
`--strict`. Measured 2026-12-03, as a return value and as a field narrowed
by `is not None`:

```python
class M:
    def __init__(self, k):
        self.last = None
        if k > 0:
            self.last = k
m = M(3); n = M(0)
print(m.last is None, n.last is None)
if m.last is not None:
    print(m.last + 1)
```

CPython prints `False True` / `4`. `pyc --strict`: `error: expression has
mixed basic types:( __pyc_None_type__ int64 )`, `fail: program does not
type`. Do not take the `{None, int64}` "round-trip" remark in
`tests/bool_or_none_fallthrough.py`'s known issue as a way through: it does
not cover a value that is read.

## The general fixes, by how many libraries they unblock

1. ~~Exceptions that propagate from a subscript or operator (175): `os.environ`,
   `Color[name]`, every library `KeyError`.~~ Done 2026-12-04:
   `os.environ[missing]` raises `KeyError` under `--strict`, as in CPython.
2. ~~A class-carrying tuple (NamedTuple, namedtuple).~~ Done 2026-12-06 ([220](closed/220-a-tuple-that-carries-its-class.md)).
3. Subclasses of `int`, `str` and `dict` that carry attributes (IntEnum,
   StrEnum, Counter, OrderedDict): [221](221-subclasses-of-int-str-and-dict.md);
   the `dict` half done 2026-12-06.
4. Big integers (177): `math`, every int-returning library.
5. Character-indexed str (203): `textwrap`, `re`, `string`.

The order these are taken in, merged with [196](196-compiling-shedskin-with-pyc.md)'s,
is the "Next steps" table in
[the issue index](README.md#next-steps-compiling-shedskin-and-the-library-set-under---strict).

## Verification

Each row closes in its own issue. This one closes when every row in
"Completable" is done or refused by a decision recorded in its issue.
