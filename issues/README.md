# issues/

Open work items for the pyc frontend and project-wide concerns: `pyc.cc`,
the `python_ifa_*` lowering, the `python.g` grammar, the `__pyc__/`
builtin module, `pyc_lib/`, the runtime (`pyc_c_runtime.h`) and the
harness. ifa-library issues are in [`ifa/issues/`](../ifa/issues/), same
conventions.

*Reorganised 2026-11-03: every open file rewritten to its current state
as an action item, one closed, one filed, two renamed to what they are
now about. Consolidated before that on 2026-09-28 (25 → 17). The previous
README, with the closure tables from 2026-09-28 to 2026-10-16, is in git:
`git show 23cd789:issues/README.md`.*

## Read first: the two rules every pyc issue is judged by

1. **CPython semantics or a compile error.** pyc compiles well-formed
   CPython 3 programs with the same semantics, for the subset typeable
   without boxing (AGENTS.md). Outcomes, worst first: a silent wrong
   answer, a crash, a run-time refusal, a compile-time refusal, a match.
   When pyc cannot do something it refuses and names the reason in
   CPython's terms.
2. **Every accommodation is flagged and non-strict**
   ([closed/171](closed/171-permissive-accommodations-must-be-flagged-and-non-strict.md)).
   Anything beyond CPython 3 or beyond static typing sits behind a named
   flag, is on under `--permissive` (the default), is **off under
   `--strict`**, and warns when it fires. Generic ifa code gets Python
   policy only through `IFACallbacks`. A corpus program with an actual
   type error is edited instead, under
   [shedskin_examples/PYC_CHANGES.md](../shedskin_examples/PYC_CHANGES.md).
   171's verification record (compile the suite with `--strict`, compare
   with CPython, then the strict corpus sweep) is how a new one is checked.

## The accommodations in the tree

Every deviation the default mode makes, with its flag. A new one is added
here when it lands; an item missing from this table is a bug under rule 2.

| deviation | flag | warns | `--strict` |
| --- | --- | --- | --- |
| `raise "message"` wrapped in `Exception(...)` | `PYC_RAISE_STRING` | at each site | refused |
| `{int, float}` widened to `float` (prints `1.0` for `1`) | `fruntime_errors` (ifa/145) | `show_numeric_coercions`, once per line | refused |
| a 64-bit literal past int64 wraps | `PYC_INT_LITERAL_WRAP` | at the literal | refused |
| a non-priming `next()` on a generator whose send cell is `{None, scalar}` delivers 0 | `PYC_SEND_NONE_ZERO` | at the `def` | refused |
| a `ctypes` `c_void_p` result or field is an `int`, NULL is 0 (CPython: `int` or `None`) | `PYC_FFI_VOIDP_INT` ([188](188-static-ctypes-subset.md)) | at each declaration | refused |
| locals possibly read before assignment are zero-filled | `--safe` | no | not set |
| the implicit-`None` fall-off replaced by a typed default | `PYC_NO_IMPLICIT_NONE=1` (opt-in) | yes | ignored, with a warning |
| `zip`/`map`/`filter`/`reversed` are eager lists (observable only through `len`, indexing or printing the object, which CPython rejects) | none: a documented representation, author's decision 2026-09-29 | no | same |
| a write to a missing field discovers the field | `IFACallbacks::discovers_fields_by_write` | no: the Python-ism, not a deviation | same |

## The plan

Ordered by value against effort. Items in one row are independent.

| order | do | why | unblocks |
| --- | --- | --- | --- |
| 1 | the silent wrong answers with a local fix: [194](closed/194-repr-of-an-empty-set.md) (one line, filed 2026-11-19), [200](closed/200-percent-d-of-a-str-prints-a-pointer.md) (filed 2026-11-19), and the decision in [175](175-an-exception-raised-in-an-operator-method-does-not-propagate.md) on a missing dict key (found 2026-11-20). [203](203-str-counts-utf8-bytes.md) is a representation decision, not a local fix. [185](closed/185-list-eq-tuple-is-true.md) closed 2026-11-14; [180](180-method-assigned-across-classes-crashes.md) has been a compile-time refusal since 2026-11-07, so it is a row 5 item; [173](173-silent-deviations-found-by-the-strict-suite-check.md) item 1 turned out to be a representation change (2026-11-14: instances copy class attributes too; two designs in the issue), so it is a decision, not a day | rule 1's worst outcome | |
| 2 | exception liveness along the call graph: [175](175-an-exception-raised-in-an-operator-method-does-not-propagate.md) steps 2 and 3 (landed 2026-12-03/04, the list bounds check with them) | the silent wrong answers on the exception side wait on it, and the up-front check is measured too expensive | ~~[179](closed/179-sequence-index-out-of-range-does-not-raise.md)~~ (closed 2026-12-04), tuple `__setitem__`, ifa/165. Not [172](172-stopiteration-value-reads-the-global-exception-slot.md), which needs exception VALUE flow (corrected 2026-11-14) |
| 3 | ~~[175](175-an-exception-raised-in-an-operator-method-does-not-propagate.md) step 1 (operators, `ZeroDivisionError`)~~ (done 2026-12-03) and [179](closed/179-sequence-index-out-of-range-does-not-raise.md) (closed 2026-12-04, every sequence) | silent memory reads and a SIGFPE on the default path | |
| 4 | the crashes: [173](173-silent-deviations-found-by-the-strict-suite-check.md) item 3 (recursion limit), [187](187-self-import-overflows-the-frontend.md) | a crash beats a wrong answer but not by much | corpus `loop` |
| 5 | the refusals of valid programs: [186](closed/186-duplicate-method-definitions-are-an-ambiguous-call.md) (closed), [189](189-unpacking-into-named-parameters.md) | each is a common idiom with a named cause | |
| 6 | [173](173-silent-deviations-found-by-the-strict-suite-check.md) item 2 through ifa/050's write-once globals | the mechanism belongs to FA | |
| 7 | [177](177-int64-overflow-at-run-time-is-silent.md): measure the checked path | the one deviation `--strict` cannot see | othello2 under `--strict` says why it differs |
| 8 | [169](169-local-class-method-reading-enclosing-local-crashes.md): wait for a program that needs it (048 closed 2026-12-10: `{None, S}` is exact) | refusals, documented, no corpus witness | |

## Next steps: compiling shedskin, and the library set under `--strict`

The goal (author, 2026-12-04): compile shedskin's own compiler, and fill
out `pyc_lib` as far as each library can be compiled statically under
`--strict`. [196](196-compiling-shedskin-with-pyc.md) tracks the first and
[217](217-which-library-gaps-are-necessarily-dynamic.md) the second. Ordered
so that work serving both goals comes first.

| order | do | why | unblocks |
| --- | --- | --- | --- |
| 1 | ~~[219](closed/219-class-values-type-and-getattr.md): `getattr`/`hasattr` with a computed name, `type(x)`, `x.__class__`, `__name__`~~ (closed 2026-12-05) | shedskin's next feasibility gate, and the smallest | shedskin's visitor dispatch (`ast_utils.py:160`); constant-name uses across `pyc_lib` |
| 2 | ~~[220](closed/220-a-tuple-that-carries-its-class.md): a tuple CreationSet that carries its class: `typing.NamedTuple`, `collections.namedtuple` with constant fields ([196](196-compiling-shedskin-with-pyc.md) item 4, [217](217-which-library-gaps-are-necessarily-dynamic.md) fix 2)~~ (closed 2026-12-06) | both goals need it | shedskin `python.py:560`; NamedTuple, namedtuple |
| 3 | ~~[221](221-subclasses-of-int-str-and-dict.md), the `dict` half: `Counter`, `OrderedDict`, `defaultdict` as subclasses of `dict`~~ (done 2026-12-06) | shedskin uses `collections.defaultdict` (`infer.py:1741`) | `Counter`, `OrderedDict`, `defaultdict` |
| 4 | shedskin's remaining imports: ~~`platform`, `importlib.util.decode_source`, `subprocess` (`run`, `check_output`)~~ (done 2026-12-06), then `shutil`, `glob` ([196](196-compiling-shedskin-with-pyc.md) item 3). One program mixing a list and a str command compiles since [222](closed/222-one-exception-class-with-two-field-types.md) | porting | shedskin's `__init__`, `config`, `makefile` |
| 5 | the `ast` module: CPython's node classes and a parser producing them ([196](196-compiling-shedskin-with-pyc.md) item 1). Plan of 2026-12-08 in 196: CPython parses and serializes, a generated `pyc_lib/ast.py` reads it; a port tree replaces `commandline()`. Step 0 done ([closed/223](closed/223-dispatch-on-an-argument-every-clone-folded.md), [closed/224](closed/224-an-undecidable-isinstance-is-not-a-demand.md): `Constant.value` reads compile as written). Steps 1 and 2 done 2026-12-08: [shedskin_port/](../shedskin_port/README.md) (a CPython no-op on all 77 programs) and the generated `pyc_lib/ast.py` (`tests/ast_bridge.py`). [closed/225](closed/225-a-visitor-over-a-heterogeneous-tree.md) (closed 2026-12-09): `NodeVisitor` over a real tree compiles. Next is one real shedskin pass through `pyc_lib/ast.py`, and [226](226-a-constants-value-over-the-whole-ast-walk.md) if that pass reads a Constant's value over a whole walk | the largest item, and the one that decides whether shedskin compiles at all; 1 to 4 pay off either way | shedskin's parse, then its analysis (196 item 5) |
| 6 | [221](221-subclasses-of-int-str-and-dict.md), the `int` and `str` half ([217](217-which-library-gaps-are-necessarily-dynamic.md) fix 3) | library set only: shedskin's source has no `enum` import and no `int`/`str` subclass, and the corpus has none (checked 2026-12-06) | `IntEnum`, `StrEnum` |

Done for this goal on 2026-12-04: exceptions from a subscript propagate
([175](175-an-exception-raised-in-an-operator-method-does-not-propagate.md),
[179](closed/179-sequence-index-out-of-range-does-not-raise.md)), so
`os.environ[missing]` raises `KeyError` under `--strict`, as in CPython
(217 fix 1). Big integers ([177](177-int64-overflow-at-run-time-is-silent.md))
and character-indexed `str` ([203](203-str-counts-utf8-bytes.md)) cut across
many libraries but are representation decisions, taken separately.

## Open issues

### Silent wrong answers (worst first)

| issue | what |
| --- | --- |
| [203](203-str-counts-utf8-bytes.md) | a str is UTF-8 bytes: `len`, indexing, slicing and iteration of non-ASCII text count bytes. Needs a representation decision. |
| [175](175-an-exception-raised-in-an-operator-method-does-not-propagate.md) | landed 2026-12-03/04: operators and item subscripts carry a check FA keeps free where nothing can raise, `7 // 0` raises `ZeroDivisionError`, `d[missing]` raises `KeyError`, `t[i] = x` raises `TypeError`, an out-of-range list index raises `IndexError` (2026-12-04). |
| [173](173-silent-deviations-found-by-the-strict-suite-check.md) | a global read before its definition sees the later value; deep recursion overflows the C stack and `setrecursionlimit` is ignored. (Class attributes stored through the class: fixed 2026-12-25.) |
| [180](180-method-assigned-across-classes-crashes.md) | `a.x = b.x` across unrelated classes compiles clean, then `a.x()` segfaults: a field holding a closure called as a method slot. |
| [177](177-int64-overflow-at-run-time-is-silent.md) | run-time int64 overflow wraps silently in every mode (othello2); literals are warned or refused. |
| [204](204-partly-initialized-module-read.md) | a circular import's read of a name not yet bound sees the later value, where CPython raises `AttributeError`. Only programs CPython stops. |

### Refused, not wrong

| issue | what |
| --- | --- |
| [172](172-stopiteration-value-reads-the-global-exception-slot.md) | `except StopIteration as e: e.value` reads the one global exception slot, the union of every raise in the program. |
| [213](213-functools-partial-and-total-ordering.md) | closed on landing 2026-11-24: `functools.partial` (positional arguments; keywords refused, 189 step 2) and `@total_ordering` (lowered on the AST with CPython's formulas). Records two measured dead ends for `partial`: fixed-arity tuple `+` overloads cost FA time where never called, and a linear variant hung itertools_more's pass 1. |
| [214](214-struct-formats-and-array-float-typecodes.md) | closed on landing 2026-11-25: `struct` takes every format code, byte order and native alignment, with typed fields for a constant format (`pack` and the `struct.` member form now lowered too); `array` gains `f` and `d`. Found and fixed `isinstance(True, int)` being False (ifa: bool now implements int64) and a bool receiver having no `>> // % **` etc. |
| [215](215-sum-of-floats-refused-under-strict.md) | open: `sum()` of a float list is refused under `--strict` (`{int64, float64}`), because the zero-iteration `return start` is typed as reachable. |
| [252](252-a-class-attribute-whose-function-the-class-does-not-tell.md) | open: a class attribute whose function is chosen at run time, and a computed `__init__`, `__new__` or `__call__`, are refused. |
| [254](closed/254-a-binary-operator-on-one-of-several-classes-is-refused.md) | closed 2026-12-25: operators on a receiver of several classes; an inherited `__iadd__` is no longer hidden by `__add__`. |
| [255](closed/255-a-bound-method-kept-in-a-variable-from-one-of-several-classes.md) | closed 2026-12-25: a bound method of one of several classes can be kept, passed on and called; one that is never called is no longer `None`. |
| [256](closed/256-a-user-defined-new-is-never-called.md) | closed 2026-12-25: a class's own `__new__` is called. |
| [257](closed/257-the-repl-cache-outlives-the-compiler.md) | closed 2026-12-25: the REPL's cache is keyed on the compiler, and a redirected file ends. |
| [258](closed/258-calling-a-class-taken-from-a-list.md) | closed 2026-12-25: a class known only at run time can be called, read and used in `isinstance`. |
| [259](259-one-module-variable-for-two-loops.md) | open: a module-level variable reused by a second loop over other classes keeps the first loop's types there, and is refused. |
| [276](closed/276-recursive-copy-of-nodes-with-mixed-constants.md) | closed 2026-12-29: a recursive copy of nodes whose field holds several types, read by a recursive function, compiles; LLVM no longer miscompiles it. |
| [277](277-one-receiver-reaches-two-versions.md) | open: a call where one receiver object reaches two versions of a method and no single argument chooses is refused, or warned about in default mode. |
| [260](closed/260-one-variable-holding-different-methods.md) | closed 2026-12-26: `for f in [b.g, b.h, plain]`, then `f(1)`, compiles. |
| [261](closed/261-a-static-method-through-objects-of-several-classes.md) | closed 2026-12-26: `o.g(1)` with `g` a static or class method and `o` of several classes compiles. |
| [262](closed/262-an-attribute-of-none-is-not-a-catchable-error.md) | closed 2026-12-26: `except AttributeError` catches an attribute read, call or store on None. |
| [263](closed/263-hasattr-of-a-property-is-false.md) | closed 2026-12-26: `hasattr` and `getattr` with a default see properties, and run the getter. |
| [264](closed/264-repr-of-an-exception-is-object.md) | closed 2026-12-26: `repr(e)`, `str(KeyError(k))` and `str(e)` of a class with its own `__init__` match CPython. |
| [265](closed/265-percent-of-a-variable-of-several-classes.md) | closed 2026-12-26: `"%s" % x` with `x` of several classes. |
| [266](closed/266-a-generators-return-value-is-none.md) | closed 2026-12-26: `next()` puts a generator's `return` value in the StopIteration. |
| [267](closed/267-an-exception-raised-in-str-is-lost.md) | closed 2026-12-26: an exception raised in `__str__`, `__repr__` or `__format__` can be caught. |
| [268](closed/268-the-value-of-a-classs-own-stopiteration.md) | closed 2026-12-27: `next(c)` calls the class's own `__next__`, and its StopIteration passes through. |
| [269](closed/269-builtin-classes-as-function-values.md) | closed 2026-12-26: `str`, `bool`, `bytes` and the container classes can be passed as functions. |
| [270](closed/270-several-builtin-classes-in-one-variable.md) | closed 2026-12-27: builtin classes, user classes and functions can share one variable. |
| [271](closed/271-sort-calls-key-more-than-once.md) | closed 2026-12-26: `sort`, `min` and `max` call `key` once per element, in order. |
| [272](closed/272-library-code-runs-on-after-an-exception.md) | closed 2026-12-26: library code and comprehensions stop where a function they call raises. |
| [273](closed/273-a-match-guard-runs-when-its-pattern-does-not-match.md) | closed 2026-12-26: a `match` guard, comparison or binding runs only when all before it matched. |
| [274](closed/274-patterns-that-did-not-compile.md) | closed 2026-12-26: `as`, captures in alternatives, `case 1, x`, `case int(n)` and `case m.C(...)`. |
| [275](closed/275-a-class-fan-out-edge-returns-to-another-classs-contour.md) | closed 2026-12-27: a visitor called with and without an extra argument was refused; a split edge went back to another class's contour. |
| [216](216-dataclasses-functions-and-operator-getters.md) | closed on landing 2026-11-25: `dataclasses.fields/astuple/asdict/replace` as methods the lowering generates when used, and `operator.attrgetter/methodcaller` with constant names lowered per call site. Found and fixed a frozen dataclass with a default raising at class creation. |
| [212](212-flow-analysis-never-finishes-a-pass-on-fysphun.md) | flow analysis never finishes pass 1 on fysphun when `int.__floordiv__` is Python-level arithmetic: a widened `{int, float}` field plus operator calls in the body. Avoided in 211 by a runtime call; the analysis defect is open, with the reproduction. |
| [211](211-round-and-floor-division.md) | closed on landing 2026-11-24: `round()` is CPython's (half to even, `ndigits` on floats and ints, `__round__`); it rounded half away from zero and had no `ndigits`. Fixed with it: `//` near int64's limits, `//=` (truncated / true division), the sign of a zero float floor quotient. |
| [210](210-re-complete.md) | `re` landed 2026-11-24: `findall`, `finditer`, `sub`/`subn` (templates and functions), `split`, named groups, backreferences, lookaround, inline and scoped flags, `re.error` with CPython's messages, CPython 3.7's empty-match rules. Fixed on the way: `fullmatch` missed alternatives, `.` matched `\n`, `[\D]` was `\d`, `(a*)*` looped forever, `groups()` was a list. `findall` with 2+ groups and `lastindex` of None are refused at run time; case folding is ASCII. |
| [208](208-enum.md) | `enum` landed 2026-11-22: `Enum`, `auto`, `unique`, aliases, `_missing_`, `__init__` on values, class-level iteration, `len`, `in`, lookup by value and by name, through new metamethods (`@__pyc_metamethod__`). `IntEnum`/`StrEnum` (no int/str subclass carrying attributes), `Flag`, the functional API are refused. `Color[missing]` raises past its handler (175). |
| [207](207-core-library-batch.md) | the core batch landed 2026-11-20: itertools, functools (`lru_cache`, `cache`, `wraps`, `cmp_to_key`), Counter/OrderedDict/deque, math (with CPython's errors), bisect, operator, time, random, string.Template. `partial`, `total_ordering`, `namedtuple`, `attrgetter` not done; `nonlocal` and builtin classes as values found unsupported. 2026-12-22: the builtin types' missing methods and arguments, and five silent wrong answers (`startswith` of a tuple, `min` of four values). |
| [205](205-textwrap.md) | `textwrap` landed 2026-11-20; widths count UTF-8 bytes (203). Fixed on the way: `del l[-1]` deleted nothing, `del` of a missing index or key did nothing, str lacked `isalpha`/`isalnum`/`expandtabs`/... |
| [206](206-argparse.md) | `argparse` is refused at the import, with the reason (decided 2026-11-20): its Namespace's attributes are named and typed at run time. Two ways to support it are recorded. |
| [202](202-os-and-pathlib.md) | `os` (now a package with a real `os.path`) and `pathlib` landed 2026-11-20, POSIX only; bytes paths, the Windows flavour and binary `Path.open()` are refused. |
| [197](197-logging.md) | `logging` landed 2026-11-19 (caller location since 2026-12-03, 217); `%(process)d`/`%(thread)d`, `exception()`, `exc_info`/`extra`, the `{`/`$` styles and `logging.handlers` are refused. |
| [195](195-typing-and-dataclasses.md) | `typing` and `@dataclass` landed 2026-11-19; `NamedTuple`, `TypedDict`, `order=True`, `fields()`/`asdict()` and a non-dataclass subclass of a dataclass are refused. |
| [189](189-unpacking-into-named-parameters.md) | `f(**d)` into named parameters (the forwarding decorator), `f(*xs)` of a list into them, and `**kw` with mixed value types. `f(*t)` of a tuple works (2026-11-14). |
| [169](169-local-class-method-reading-enclosing-local-crashes.md) | a local class whose captured value has a different type per call (one prototype per class statement). |

### Crashes and tracking

| issue | what |
| --- | --- |
| [218](218-list-index-bounds-check-without-the-cost.md) | the list bounds check's cost (landed 2026-12-04; every out-of-range index raises): corpus wall within 1 % of no check, but timsort on C about 11 % slower and score4 on C about 5 %. Where that goes is unmeasured. |
| [242](242-subclasses-of-list-set-and-tuple.md) | a subclass of `list` or `tuple` is refused; `dict`, `set` and `frozenset` subclasses work (2026-12-24). |
| [187](187-self-import-overflows-the-frontend.md) | `import X` from `X.py` recurses without bound in the frontend. |
| [217](217-which-library-gaps-are-necessarily-dynamic.md) | tracking: which `pyc_lib` gaps are necessarily dynamic under `--strict` (only `argparse` as a whole) and which are porting work or general pyc fixes. |
| [188](188-static-ctypes-subset.md) | **foreign calls**: the static `ctypes` subset landed 2026-11-11; callbacks, out-parameters, arrays, unions and `--jit` are not done. |
| [226](226-a-constants-value-over-the-whole-ast-walk.md) | a function reading a Constant's `value`, applied to every node `ast.walk` yields, does not compile: one call edge brings all ~120 node types, so the per-Constant split the demand asks for has nowhere to land. Not yet known to block shedskin. |
| [196](196-compiling-shedskin-with-pyc.md) | **compiling shedskin itself**: `ast` (CPython's parser and node classes), `getattr` with a computed name, about 15 standard-library modules, `NamedTuple`. |
| [025](025-shedskin-examples-coverage.md) | **the corpus**: all 77 compile since 2026-11-10 (othello3 in about 230 s, measured 2026-12-09 and unchanged by that day's commits; about 170 s on 2026-11-10, ifa/207 and ifa/186), 59 match, 17 unverifiable by the sweep and verified by hand, othello2 differs (177); the two edit candidates. |

### Closed on 2026-11-03

| closed | why | residual now in |
| --- | --- | --- |
| [110](closed/110-tuple-from-iterable-returns-a-list.md) | `tuple(x)` is a real tuple in every mode since 2026-09-28 | 175 step 3 (`tuple.__setitem__`); the eager lists are in the table above |

### Closed on 2026-11-13

| closed | why | residual now in |
| --- | --- | --- |
| [007](closed/007-decorators-not-applied.md) | property setters and deleters, `property(...)` with any getter, class-based decorators, and decorators on methods (which were being dropped) all work | the file's own Residuals list, each a named refusal; 173 item 1 |
| [182](closed/182-kwargs-and-keyword-only-parameters.md) | keyword-only parameters, `**kw`, named parameters after `*args`, and `f(*t)` / `f(**d)` into a `*args` / `**kw` callee all work; a call-site `*t` was being passed as one argument | [189](189-unpacking-into-named-parameters.md) |

### Closed on 2026-11-19

| closed | why | residual now in |
| --- | --- | --- |
| [191](closed/191-base-class-named-through-a-module.md) | a base class named through a module (`class C(m.B)`) resolves like `m.B` in an expression | |
| [192](closed/192-multi-line-parenthesized-import.md) | `from m import (...)` across lines parses | |
| [193](closed/193-zero-argument-super.md) | zero-argument `super()` works; it asserted in every method | |
| [198](closed/198-base-method-call-through-a-wrapper-reaches-the-override.md) | `Base.m(self)` and `super().m()` needing a wrapper (a default, reordered keywords, `*args`, `f(*t)`) call the base method, not the receiver's override | |
| [199](closed/199-percent-r-in-a-computed-format.md) | `%r` and `%a` in a computed format give the repr | `%a` of non-ASCII is refused (no `ascii()`) |

### Closed on 2026-12-22

| closed | why | residual now in |
| --- | --- | --- |
| [227](closed/227-copying-a-bound-method-or-a-class.md) | `copy.copy`/`copy.deepcopy` of a bound method or a class matches CPython: the library defines each type's copy behind a private hook, `__pyc_deepcopy__` | [226](226-a-constants-value-over-the-whole-ast-walk.md) |

### Closed on 2026-12-09

| closed | why | residual now in |
| --- | --- | --- |
| [225](closed/225-a-visitor-over-a-heterogeneous-tree.md) | `ast.NodeVisitor` over a parsed tree compiles under `--strict` and matches CPython: the stage-0 hoist is the default, every test it once broke has a demand-driven exit, and the stall guard no longer stops a run that is reaching new code or holds off on a futile plateau | [226](226-a-constants-value-over-the-whole-ast-walk.md) |

### Closed on 2026-12-06

| closed | why | residual now in |
| --- | --- | --- |
| [222](closed/222-one-exception-class-with-two-field-types.md) | `CalledProcessError` raised with a list `cmd` and a str `cmd` in one program compiles, as shedskin needs: route 4's `UNTAGGED_DISPATCH` now also fires on two untagged receivers dispatched to different functions, and splits the method contour per receiver CreationSet. Corpus identical but for softrender's +1 EntrySet | [172](172-stopiteration-value-reads-the-global-exception-slot.md): a handler's `repr(e.output)` over `{bytes, str}` (`tests/subprocess_mixed_output.py`) |
| [220](closed/220-a-tuple-that-carries-its-class.md) | `typing.NamedTuple` and `collections.namedtuple` are tuples whose type is their class, matching CPython; a class value is exact (`type(o)` over a class and its subclass); shedskin's `VarLookup` compiles | the file's refusals: a run-time class tag for a value-dependent `{tuple, NamedTuple}` merge, `_replace`/`_asdict`/`_make`, computed field lists; and the general heterogeneous-tuple limits it lists |

### Closed on 2026-12-05

| closed | why | residual now in |
| --- | --- | --- |
| [219](closed/219-class-values-type-and-getattr.md) | class values at run time (`type`, `__class__`, `__name__`, `is`), and `getattr`/`hasattr` with a literal or computed name, with a default, and `AttributeError` for an unset field; every use in shedskin's source compiles | the file's three gaps, each a refusal: a computed `getattr` with no default on a maybe-unset member, a name grown in a loop, keyword arguments |

Every archived file starts with a dated closure note. The archive is
[`closed/`](closed/).

## Conventions

- Filenames: `NNN-short-slug.md`, NNN zero-padded and never reused; the
  numbers are independent of `ifa/issues/`. A number is cited from code
  comments and sidecars, so a renamed slug keeps its number. One issue per
  file. Cross-link with relative paths; `make test-links` checks them.
- A status line at the top: `open`, or `closed` with a date. Closed issues
  move to `closed/` with a closure note saying why and where any residual
  went.
- **Keep an open issue current, not chronological.** When a finding
  supersedes a section, rewrite it and cite the old text by
  `git show <commit>:<path>`. A reader must be able to act on the file as
  it stands. Dead ends stay only as "do not re-run" rows with the
  measurement that killed them.
- Every issue carries a runnable repro (CPython's output beside pyc's),
  the mechanism as far as measured, the plan, the dead ends, and
  verification.
- **Re-verify before trusting a status.** Several issues here were fixed
  as a side effect of other work, and several "open" repros no longer
  reproduced.

## Marking a test as a known issue

A filed bug should have a test that fails on purpose. Put the issue
reference in `tests/<name>.py.known_issue`, and write the check files to
describe the **correct** behaviour (what CPython does). The run reports it
as `KNOWN`, lists it with its issue, and does not fail the suite. The day
the bug is fixed the test turns `PASS` by itself; then delete the sidecar.
When an issue is closed or merged, repoint its sidecars.

`.expect_fail` / `.python.expect_fail` (`XFAIL`) are different: they
record an ACCEPTED divergence, and under rule 2 an accepted divergence is
an accommodation that the table above must list. Re-check them: a marker
whose test now matches CPython is silently inert. `raise_string`'s output
matches only because its `except Exception` also catches CPython's
`TypeError`; its accommodation is real.

## When a corpus-only bug should get a minimal test

**Minimise when the bug has a local trigger**: the tell is that you can
name the construct. **Do not minimise an emergent or stateful bug by
guessing**: closed/045 (tonyjpegdecoder's second `main()` hung) is the
counter-example, where the obvious reduction passed while the program
still hung. Bisect the real program; if two successive cuts produce
different diagnostics, that is the finding. For a convergence bug, assert
the property with the probes (`PYC_DBG_STAGES`, `PYC_DBG_OSC`). **Always
check a reduction fails for the SAME reason**: the same diagnostic at the
same construct, or the same wrong output. One that fails differently has
found a different bug; file that separately.

## When to file here vs fix now

File when the fix is more than about an hour and does not block the
current task, needs a design decision, or touches a subsystem the task is
not auditing. Fix now when it blocks the task, or when it is a one-line
fix whose test you are already writing.
