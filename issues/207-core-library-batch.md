# 207 — the core library batch: itertools, functools, collections, math, bisect, operator, time, random, string

**Status:** open for its residuals. Landed 2026-11-20. The modules pyc
already had were mostly stubs (`itertools` had `count` and `product`,
`functools` only `reduce`), and these are the ones most programs touch.
Every addition matches CPython 3.12 on both backends and under `--strict`.

## What is there

- **itertools**: `chain` (and `chain.from_iterable`), `islice`, `repeat`,
  `cycle`, `accumulate`, `groupby` (one shared lookahead; a group ends when
  the outer iterator moves on, as the C implementation's does),
  `zip_longest`, `pairwise`, `batched`, `compress`, `dropwhile`,
  `takewhile`, `filterfalse`, `starmap`, `permutations`, `combinations`,
  `combinations_with_replacement`. Each is a generator that consumes its
  input exactly as CPython's documented equivalent does; `islice` and
  `batched` check their arguments when called.
- **functools**: `lru_cache` (bare, `()`, `maxsize=N`, `None`, with
  `cache_info` and `cache_clear` and CPython's eviction order), `cache`,
  `wraps` and `update_wrapper` (the wrapper unchanged: pyc functions have
  no `__name__` to copy), `cmp_to_key`.
- **collections**: `Counter` (arithmetic, in-place operators, `most_common`
  in CPython's order, 3.10's equality), `OrderedDict` (`move_to_end`,
  `popitem(last=)`, order-aware `==`), and `deque`'s `maxlen`, `rotate`,
  `extendleft`, `insert`, `remove`, `count`, `index`, `reverse`, `copy`,
  item assignment and deletion, and repr. `defaultdict` gains
  `default_factory`, `setdefault`, `pop`, `update`, `copy`, `clear`.
- **math**: `gcd`, `lcm`, `factorial`, `comb`, `perm`, `isqrt`, `prod`,
  `isclose`, `isnan`/`isinf`/`isfinite`, `trunc`, `copysign`, `frexp`,
  `modf`, `ldexp`, `log1p`, `expm1`, `erf`, `erfc`, `gamma` and `lgamma`
  (CPython's own Lanczos code, not libm's), `cbrt`, `exp2`, the inverse
  hyperbolics, `hypot` of any number of coordinates, `dist`, `fsum`
  (CPython's exact algorithm), `sumprod`, `remainder`, `nextafter`, `ulp`,
  `nan`. **Every function now raises CPython's errors**: `sqrt(-1)`,
  `log(0)`, `acos(2)` are ValueError, `exp(1000)` OverflowError,
  `floor(inf)` OverflowError. They returned nan or inf, or for floor an
  arbitrary integer.
- **bisect** (new): `bisect_left`/`bisect_right`/`insort_*` with `key=`.
- **operator** (new): the operator functions and `itemgetter`.
- **time**: `perf_counter`, `monotonic`, `process_time` and their `_ns`
  forms, `time_ns`, `struct_time`, `gmtime`, `localtime`, `mktime`,
  `strftime` of a struct_time or 9-tuple (CPython's range checks),
  `asctime`, `ctime`.
- **random**: `choices` (weights and cum_weights), `gauss` (with its saved
  second value), `normalvariate`, `expovariate`, `lognormvariate`,
  `randrange` with a step and CPython's errors, `randbytes`. A seeded run
  draws CPython's exact values.
- **string**: `Template` (`substitute`, `safe_substitute`,
  `get_identifiers`, `is_valid`, CPython's invalid-placeholder message).

## Found and fixed on the way

Compiler:

- **A lambda anywhere inside a comprehension crashed flow analysis**
  (`make_AVar`, a display index out of range). A function's nesting depth
  counted the comprehension's scope, which pyc lowers inline, so the
  lambda's depth was one more than its display. `PycScope::inline_scope`
  marks comprehension scopes and the depth skips them.
- **A keyword argument in a decorator call asserted** (`@lru_cache(maxsize=None)`):
  decorator arguments were all added as positionals.
- **Calling an object whose `__call__` takes `*args`, defaults,
  keyword-only or `**kw` parameters failed to resolve**: the synthesized
  forwarder had the formal count and nothing else. It now mirrors the
  `__new__` wrapper (named formals, packed `*`/`**`, `__call__`'s
  defaults).
- **A raise inside a generator consumed by `list()` or `tuple()` escaped
  the handler** (the items before the raise were returned, and the
  exception was reported unhandled later): those intercepts now get the
  exception check a call gets.
- **`list(it)` of a list, tuple, range, str or slice iterator** was an
  unresolved member.
- **The LLVM backend's float `!=` was the ORDERED compare**, so `x != x`
  was false for a NaN (C's, and Python's, is true). `isnan` and every NaN
  test differed between the backends.

- **A `__pyc_c_call__` counted as a call's arguments when sizing the
  tuple methods.** Once a program has any `*args` function, the largest
  call's argument count sets the highest tuple arity the generated tuple
  methods cover, and a C call passes two values per argument: the new
  13-argument `time.strftime` made it 28, and `import logging` took 5 s
  of frontend instead of under 1 (all four logging tests timed out in
  `make test`). The frontend intrinsics are now left out of that scan.
  Still open: the generated source's parse cost grows steeply with arity,
  so a genuine call of about 13 or more arguments in a program that also
  has a `*args` function will be slow to compile (an unused 13-argument
  call measured 52 s of frontend and 177 s of if1-finalize).

Builtins:

- **`reversed(x)` ignored `__reversed__`** and indexed `0..len-1`, so
  `reversed(some_dict)` read the dict with integer keys. It dispatches
  `__pyc_reversed__`: a class defining `__reversed__` gets a synthesized
  bridge, dict reverses its keys, and the sequence protocol is the
  default.
- **`abs()` ignored `__abs__`** and returned `-0.0` for `-0.0`. int, float
  and bool define `__abs__` and `abs` dispatches.

## Not done, and why

| what | why | where |
| --- | --- | --- |
| `functools.partial` | forwarding its stored arguments needs `f(*a, *b)` (PEP 448, not in pyc's grammar) or `f(*(a + b))`, whose concatenated tuple has no compile-time length (189) | |
| `functools.total_ordering` | it adds methods to a class at run time | |
| `collections.namedtuple` | a tuple subclass, as `typing.NamedTuple` | [196](196-compiling-shedskin-with-pyc.md) item 4 |
| `operator.attrgetter`, `methodcaller` | an attribute read by a run-time name | 196 item 2 |
| `defaultdict` repr | it prints the factory's repr (`<class 'list'>`), which pyc cannot produce; refused with NotImplementedError | |
| `isinstance(Counter(), dict)`, `isinstance(OrderedDict(), dict)` | ~~False here: they wrap a dict~~ True since 2026-12-06: they and `defaultdict` subclass dict ([221](221-subclasses-of-int-str-and-dict.md)) | |
| results past 64 bits (`factorial(21)`, `comb(70, 35)`) | wrap, as all pyc int arithmetic does | [177](177-int64-overflow-at-run-time-is-silent.md) |

## Gaps found, not fixed

- **`nonlocal`** is not supported (closed/001 left mutable captures out of
  scope): a nested function assigning an enclosing local is a compile error.
- **A builtin class as a value** (`f = list; f(x)`) is refused, and
  `x is list` emits invalid C (a C compile failure, not a wrong answer).
- **A generator that never yields a typed value** in some contour (it
  iterates an empty literal, or raises before yielding) leaves its value
  type empty: "unresolved member 'nextval'". The empty-literal family of
  [ifa/072](../ifa/issues/072-FA-empty-container-notype-current-mechanism-and-plan.md).
- **A module-level variable reused with another type** (`for f in names:`
  then `f = open(...)`) is a union pyc refuses; CPython rebinds.
- ~~`string`'s Python 2 names~~ removed 2026-12-03
  ([217](217-which-library-gaps-are-necessarily-dynamic.md)): no program
  used them, and CPython 3 raises AttributeError, which pyc now matches at
  compile time. `printable` is built from `ascii_letters`.

## Tests

`itertools_more`, `functools_cache`, `collections_more`, `math_more`,
`bisect_operator`, `time_more` (independent of the time zone),
`random_more`, `string_template`, `reversed_protocol`, `abs_dispatch`,
`comprehension_lambda`, `decorator_keyword_args`, `call_object_signatures`,
`generator_raise_through_list`, `list_of_iterator`, `float_nan_compare`:
both backends and `--strict`.

## Verification (2026-11-21)

`make test` green after `make clean` (e2e 581 passed, 0 failed, 18 known,
on both backends). Corpus `check` sweep `check__default__f430bd66+8a134d9c`
against the previous one, `check__default__020ede00+4ce3adec`: no program
changed verdict. compile_fail 0, run_fail 0, and stdout_differs 1
(`othello2`, which differed before this batch too). CreationSets went from
2791 to 3025 as shapes went from 812 to 872 with the larger library, so the
count per shape moved only from 3.44 to 3.47.

## The builtin types and functions, 2026-12-22

A probe of 129 one-line programs against CPython found 59 that differed,
most in the builtin types rather than the modules. Landed, on both backends
and under `--strict` (`tests/str_affix_partition_title.py`,
`str_translate_format_map`, `dict_set_methods_batch`,
`number_bytes_methods_batch`, `builtin_functions_batch`,
`counter_with_defaultdict`):

- **Silent wrong answers fixed.** `str`/`bytes` `startswith` with a tuple
  answered False. `min`/`max` of four or more values took the fourth as
  `key` (`min(4, 3, 2, 1)` was 2). `list.remove` of a missing item did
  nothing. `!a` and a literal `%a` did not escape. `dict.f(x)` for a
  one-argument static method was compiled as `dict(x)`.
- **str**: `removeprefix`, `removesuffix`, `partition`, `rpartition`,
  `title`, `casefold`, `translate`, `maketrans` (two arguments),
  `format_map`, `endswith`/`startswith` bounds. **dict**: `popitem`,
  `fromkeys`, `pop` with a default, `|`, `|=`. **set**, **frozenset**:
  `issubset`, `issuperset`, `isdisjoint` and the four orderings.
- **int**: `bit_length`, `to_bytes`, `from_bytes`, `is_integer`,
  `as_integer_ratio`, `conjugate`. **float**: `is_integer`, `hex`,
  `as_integer_ratio`, `conjugate`. **bytes**: `fromhex`, `endswith`.
- **functions**: `enumerate`'s `start`, `min`/`max` `default=`, `zip` of
  three and four and `strict=`, three-argument `pow`, `iter(f, sentinel)`,
  `format`, `ascii`.
- A program using both `Counter` and `defaultdict(int)` did not build.

**A static method of a builtin** (`str.maketrans`) resolves on the builtins
that are not records. **Library code does not propagate an exception out of
a call**, so a library function that uses the result of a call that can
raise must test `__pyc_exc__` first: `format_map` read a missing key's
undefined value and crashed.

Not provided: `d.update(b=2)`, indexing by a `slice` object, `memoryview`,
`complex` methods, `union` and the like with several arguments, `zip` of
more than four, `min`/`max` of more than eight values (all compile errors),
`bool.to_bytes` and `bool.bit_length`, one- and three-argument `maketrans`.
`min`/`max` with `key=` and several values call `key` more than once per
value, which only a `key` with side effects shows. Values past 64 bits
raise OverflowError ([177](177-int64-overflow-at-run-time-is-silent.md)).

`enumerate`'s `start` broke plcfrs by moving ids onto an FA defect, fixed in
[ifa/225](../ifa/issues/closed/225-FA-a-split-edge-goes-back-by-a-recorded-route.md).

Defects met on the way and not fixed:

- ~~`*rest` in `min`'s signature made unrelated `key=` calls fail to match~~
  (`l.sort(key=f)`: "next() got an unexpected keyword argument 'key'"). Fixed
  2026-12-23, [ifa/226](../ifa/issues/closed/226-FA-a-keyword-call-tests-candidates-at-each-others-positions.md).
- An earlier `format_map` met a list confluence that `IFA_DBG_ELEMCONF`
  calls `SEPARABLE-UNRELATED` (int and str in one list CreationSet of seven
  creation points: `out` lists and dict storage) and that no stage split; the
  analysis stopped by itself at 42 violations. It formatted `mapping[name]`
  inline, in a helper that raised. The landed version does not meet it, under
  any of 16 id paddings, so there is no repro to file.

Verified: both suites 695/0, the other gates green, and a corpus `check`
sweep (`190bd743+19ab30bd`) with every verdict and warning count unchanged.
The cost is +1.0% EntrySets and +2.5% CreationSets over the corpus, about 50
CreationSets in every program, from the larger prelude.

## Batch 3 (2026-12-23): heapq, tee, ChainMap, statistics, base64, binascii, shlex

Compared with CPython 3.12.8's sources; the local CPython is 3.13, so where
the two versions differ the tests leave the case out.

- **heapq**: `merge` (lazy, stable, `key`, `reverse`), `nlargest`,
  `nsmallest`. A `merge` whose inputs are all empty literals has no element
  type and is refused (ifa/072).
- **itertools**: `tee`.
- **collections**: `ChainMap`, with live `keys()`/`values()`/`items()`.
- **statistics** (new): `mean`, `fmean`, `geometric_mean`, `median` and its
  `_low`, `_high`, `_grouped`, `mode`, `multimode`, `variance`, `pvariance`,
  `stdev`, `pstdev`, `quantiles`, `covariance`, `correlation`,
  `linear_regression`. CPython computes with Fractions and rounds once. Here
  the same exact sums are lists of floats, rounded once by testing the
  candidate result against the half-way point, so results agree to the last
  bit (60 random data sets in the test). `mean`, `median`, `variance` and
  `pvariance` of ints are an int or a float by value in CPython: widened to
  float with a warning, refused under `--strict`. Not provided:
  `harmonic_mean`, `NormalDist`.
- **base64** (new): b64, urlsafe, b32, b32hex, b16, b85, `encodebytes`,
  `decodebytes`. Not provided: ascii85, the file functions.
- **binascii** (new): `b2a_base64`, `a2b_base64`, hex both ways, `crc32`.
- **shlex** (new): `split`, `quote`, `join`. Not provided: the lexer class.
- shlex agreed with CPython on 12,000 random strings, base64 on 15,000,
  except for strict-mode messages that 3.13 changed.

Found and fixed: ifa/226 above; **`not x` of a float did not compile**
(`float.__not__` used an int-only primitive); **`math.sumprod` of floats was
a plain sum**, not CPython's triple-length one.

Found, not fixed (all compile errors): indexing a list literal that mixes
ints and floats (`x = [1.0, 2]; x[k]`); calling a union of two functions
whose parameters are in different orders by keyword.

Verified: 708 tests on each backend, the other gates, and a corpus `check`
sweep (`fdf27b91+81129c80`) with every verdict and warning count unchanged.

## Batch 4 (2026-12-23): csv, datetime, io, text newlines

- **csv** (new): `reader`, `writer`, dialects and their registry,
  `DictReader`, `DictWriter`, `field_size_limit`. A row is a list of str; rows
  written with mixed types must be tuples. Not provided: `Sniffer`,
  a `QUOTE_NONNUMERIC` reader, `DictReader` rows longer than the field names.
  Identical to CPython on 120,000 random lines; about three times slower than
  CPython's C module (200,000 rows in 0.59 s against 0.20 s).
- **datetime** (new): all six classes, with `strptime`, `strftime`, the ISO
  parsers, `fold`, time-zone conversion and subclasses. The module's header
  lists the differences: the fields can be assigned, and a timedelta divides,
  or multiplies by a float, only within 64 bits of microseconds (292,000
  years), raising OverflowError past that. Compared with CPython on random
  input: 15,000 `strptime` formats, 45,000 ISO strings, 36,000 lines of date
  and zone arithmetic and 18,000 of local time in each of three zones, with no
  difference; timedelta arithmetic differs only past the 64-bit limit.
- **time**: `strptime`, and slices of a `struct_time`.
- **io**: `StringIO` and `BytesIO` have positions, overwriting, `truncate`,
  line reading and `newline`.
- **open**: `buffering`, `encoding` (utf-8 and ascii), `errors` and `newline`.
  A text read did not turn `\r\n` into `\n`; it does now.
- **A number on the left of a class's reflected operator**, `2 * v` with
  `V.__rmul__`, was refused. `int` and `float` now hand it over.
  The test for it in `int.__add__` folds away, but the `goto` it left stopped
  `+` from being inlined at every site. The inliner now sees through a branch
  that folded, which also inlines `int.__ne__`.

Found and fixed: ifa
[227](../ifa/issues/closed/227-a-none-or-several-lists-receiver-is-refused.md),
and [228](../ifa/issues/closed/228-a-dispatch-whose-targets-return-different-c-types.md),
which printed wrong values with no warning; and
[228](closed/228-return-notimplemented.md), `return NotImplemented`.

Found, not fixed (compile errors): calling a method only a subclass has on
the result of `type(self)(...)`, in a program where the base class makes that
call too; looping over a tuple of mixed types; `object.__new__(C)` in a module
function.

Verified: 715 tests on each backend, the other gates, and a corpus `check`
sweep (`a9e2b8db+a5596157`) with every verdict and warning count unchanged.
A program that imports `time` has about 4 more EntrySets and 55 more
CreationSets, the module `time.strptime` lives in; the others about 6
CreationSets. Compile time of a small program is unchanged.

## Batch 5 (2026-12-23): glob, shutil, tempfile, errno, stat, abc

- **glob**: `glob`, `iglob`, `escape`, `has_magic`, with `root_dir`,
  `recursive` and `include_hidden`. Not provided: `dir_fd`, bytes.
- **shutil**: the copies, `copytree`, `ignore_patterns`, `rmtree`, `move`,
  `which`, `get_terminal_size`. Not provided: archives, `disk_usage`, `chown`,
  `rmtree`'s `onerror`/`onexc`; `copystat` does not copy extended attributes.
- **tempfile**: `mkstemp`, `mkdtemp`, `mktemp`, `gettempdir`,
  `NamedTemporaryFile`, `TemporaryFile`, `TemporaryDirectory`. Not provided:
  `SpooledTemporaryFile`. CPython deletes what nobody closed when the object
  is collected; pyc does it in an exit handler. These functions return a text
  or a binary file by their mode, so the frontend picks the function from a
  literal mode (`lower_mode_calls`), as `open()` does; a text mode known only
  at run time raises.
- **errno** and **stat** (new), and in `os`: `chmod`, `utime`, `urandom`,
  `fdopen`, `get_terminal_size`.
- **OSError** has `errno`, `strerror`, `filename` and `filename2`, `None` on
  one the program raises. Not provided: `OSError(errno, strerror)`, which in
  CPython makes the subclass for the errno.
- **abc**: `ABC`, `metaclass=ABCMeta`, `@abstractmethod` on methods,
  properties, class and static methods. The frontend takes them off
  (`lower_abc`), and the constructor of a class with an abstract method left
  raises CPython's TypeError before `__init__`. A base-class keyword was a
  syntax error; any but `metaclass=ABCMeta` is now refused by name. Not
  provided: `register()`.
- **`...`** was a syntax error outside a subscript. It is `Ellipsis` now.

Found and fixed: [232](closed/232-inherited-init-ignores-the-mro.md), which
built an instance of the wrong class with no warning.

Found, not fixed (a compile error):
[ifa/229](../ifa/issues/229-shared-member-position-across-mixin-subclasses.md).

Verified: 736 tests on each backend, the other gates, and a corpus `check`
sweep (`4e573f8a+34c03f4b`) with every verdict and warning count unchanged.
Every program has about 5 more CreationSets, the `OSError` attributes, and one
that opens a file about 23.

## Batch 6 (2026-12-23): contextlib

- **contextlib**: `contextmanager`, `closing`, `suppress`, `nullcontext`,
  `redirect_stdout`, `redirect_stderr`, `chdir`, `AbstractContextManager`. Not
  provided: `contextmanager` called as a function, a context manager as a
  decorator, `ExitStack`, the async ones.
- `@contextmanager` is lowered at the def (`lower_contextmanager`): the
  generator moves to a hidden name, and the function, with its own signature,
  returns a manager over it. Each `suppress(A, B)` call is a class of its own.
- **Generators** have `throw(e)` and `close()`, also through `yield from`, and
  `GeneratorExit` exists. The exception goes through the generator's own
  object, as a sent value does, so a generator nobody throws into has no test
  after its yields. CPython also closes a generator when it is collected; pyc
  does not, so a `finally` in one abandoned half way does not run.

Found and fixed, four of them silent wrong answers:
[233](closed/233-with-passes-no-exception-type.md) (`__exit__` got no exception
type), [234](closed/234-issubclass-at-run-time.md),
[235](closed/235-isinstance-tuple-of-a-global-loses-a-branch.md),
[236](closed/236-print-ignores-a-replaced-sys-stdout.md) and
[237](closed/237-finally-is-skipped.md) (`finally` skipped by `return`).

Found, not fixed: [ifa/230](../ifa/issues/230-FA-two-save-lists-share-a-creation-set.md),
a compile error. `str(KeyError("x"))` is `x`, where CPython prints `'x'`: an
exception's `args` is a string here, not a tuple.

Verified: 757 tests on each backend, the other gates, and a corpus `check`
sweep (`fbda5163+44aa345c`) with every verdict and warning count unchanged.

## Batch 7 (2026-12-23): fractions, calendar, queue

- **fractions**: `Fraction` with every operator, comparison and conversion,
  parsing, `limit_denominator`, and the `f`, `F` and `%` formats. The numerator
  and denominator are int64, and a result that does not fit raises
  `OverflowError` ([177](177-int64-overflow-at-run-time-is-silent.md) is about
  plain ints, which wrap). Comparing and `float()` go through 128 bits and are
  exact. Refused: a whole-number `Fraction` as an exponent, whose result type
  depends on its value; the `e` and `g` formats. `sum(xs)` needs
  `Fraction(0)` as its start.
- **calendar**: everything but the locale classes and the command line.
  Weekdays and months are plain ints, since there is no `IntEnum`
  ([208](208-enum.md)), so `repr()` of one, and `print(monthrange(2024, 2))`,
  shows `3` where CPython 3.12 shows `calendar.THURSDAY`. `weekday()` and
  `monthrange()` declare that as an accommodation (`PYC_CALENDAR_INT_DAY`): a
  warning, and refused under `--strict`. **Not caught:** `repr()` of a constant
  such as `calendar.MONDAY`, which is silent in both modes.
- **queue**: `Queue`, `LifoQueue`, `PriorityQueue`, `SimpleQueue`. There are no
  threads, so a `get()` or `put()` that would wait for ever raises
  `RuntimeError`; one with a timeout waits and raises `Empty` or `Full`. A
  subclass that defines `_init` is refused.
- `sys.getdefaultencoding()`.

Found and fixed: [238](closed/238-str-center-odd-space.md) and
[239](closed/239-floor-ceil-and-divmod-ignore-an-objects-method.md).

Verified: `test_pyc.py` 769/769 on C and on LLVM, and the unit, IR, V-language,
grammar, explorer and link gates. `calendar`'s accommodation was added after
those runs; its four tests were rerun on both backends. Corpus sweep
`66045480+212cf549` against `fbda5163+44aa345c`: all 77 verdicts and warning
counts the same (`othello2` differs from CPython in both).

## Batch 8 (2026-12-23): pprint

`pprint`, `pp`, `pformat`, `saferepr`, `isreadable`, `isrecursive` and
`PrettyPrinter`, whose `format` a subclass may override. A port of CPython 3.12's
module that picks the layout from the object's class instead of its `__repr__`:

- a mixed tuple's elements are laid out each in its own type, through
  `tuple.__pyc_map__`;
- a dataclass whose `__repr__` is the generated one hands over its fields through
  `__pyc_dc_pprint__`, a method the lowering adds when the program loads
  `pprint` (`python_ifa_dataclass.cc`), so a program without it is unchanged;
- `OrderedDict`, `Counter`, `deque` and `ChainMap` have CPython's layouts.

Not there: sorting keys that have no `<`, which raises (CPython orders them by
address; `sort_dicts=False` prints them); a `defaultdict`, refused as its
`repr()` is; a dict or list of mixed value types, which pyc cannot hold.

Found and fixed: [243](closed/243-empty-set-and-range-text.md), and
[244](closed/244-a-store-in-a-shared-init-was-dropped.md), a store pyc dropped
when a base class and its subclass share an `__init__`. Found and filed:
[240](closed/240-dict-views-are-one-shot-iterators.md),
[241](closed/241-slice-objects-carry-sentinel-bounds.md),
[242](242-subclasses-of-list-set-and-tuple.md). Also seen: `sorted([])` on a
literal that is never filled is a compile error, and a set of ints prints in
insertion order, not CPython's.

Verified on the final code: `test_pyc.py` 776/776 on C and on LLVM, and the unit,
IR, V-language, grammar, explorer and link gates. On Python 3.12 with clang 20,
785/785 on LLVM and 784 on C, where `datetime_datetime` timed out on a loaded
machine and passes alone (27 s to compile, 26 s before). Corpus sweep
`ff3e860e+eb20b86c` against `66045480+212cf549`: all 77 verdicts and warning
counts the same.
